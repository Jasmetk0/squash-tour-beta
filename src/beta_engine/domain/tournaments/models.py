"""Tournament templates and calendar domain models (config-driven)."""

from __future__ import annotations

from enum import Enum
from math import ceil, log2
from typing import Any, Literal

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, computed_field, model_validator

from beta_engine.domain.rankings.points import (
    CLASSIC_SECTION_POINTS_GEOMETRY_V1,
    POINTS_GEOMETRY_OVERRIDE_KEY,
    classic_section_point_stages,
)


TourLevel = Literal["WORLD_TOUR", "ELITE_TOUR"]
SeasonCalendarEventStatus = Literal["planned", "active", "completed", "cancelled", "scheduled"]


class TournamentEditionRankingStatus(str, Enum):
    RANKED = "ranked"
    UNRANKED = "unranked"


class LuckyLoserRules(BaseModel):
    """Rules metadata for lucky-loser substitution behavior."""

    enabled: bool = True
    max_spots: int = Field(ge=0)
    replacement_window: str = "pre_main_draw_round_1"


class TournamentPointDistribution(BaseModel):
    """Optional inline point distribution for template categories."""

    winner: int = Field(ge=0)
    finalist: int = Field(ge=0)
    semifinalist: int = Field(ge=0)
    quarterfinalist: int = Field(ge=0)
    round_of_16: int = Field(default=0, ge=0)
    round_of_32: int = Field(default=0, ge=0)


PRIZE_MONEY_STAGE_ORDER: tuple[str, ...] = (
    "qualification_round",
    "qualification_semifinal",
    "qualification_final",
    *tuple(f"group_position_{position}" for position in range(128, 0, -1)),
    "main_draw_participant",
    "round_of_128",
    "round_of_64",
    "round_of_32",
    "round_of_16",
    "quarterfinal",
    "semifinal",
    "finalist",
    "champion",
)


def _validate_prize_money_configuration(
    *,
    table: dict[str, int | None],
    currency: str | None,
) -> str | None:
    """Validate Master §19.1 stage payouts without inventing missing values."""

    normalized_currency = currency.strip().upper() if currency else None
    if normalized_currency is not None and (
        len(normalized_currency) != 3 or not normalized_currency.isalpha()
    ):
        raise ValueError("prize_money_currency must be a 3-letter currency code")

    unknown_stages = sorted(set(table) - set(PRIZE_MONEY_STAGE_ORDER))
    if unknown_stages:
        raise ValueError(
            "prize_money_table contains unsupported finishing stages: "
            + ", ".join(unknown_stages)
        )

    known = [
        (stage, table[stage])
        for stage in PRIZE_MONEY_STAGE_ORDER
        if stage in table and table[stage] is not None
    ]
    if known and normalized_currency is None:
        raise ValueError(
            "Configured prize-money payouts require prize_money_currency"
        )

    previous_stage: str | None = None
    previous_amount: int | None = None
    for stage, amount in known:
        assert amount is not None
        if amount < 0:
            raise ValueError("prize-money payouts cannot be negative")
        if previous_amount is not None and amount <= previous_amount:
            raise ValueError(
                "Known prize-money payouts must strictly increase with finishing stage "
                f"({previous_stage}={previous_amount}, {stage}={amount})"
            )
        previous_stage = stage
        previous_amount = amount
    return normalized_currency


class TournamentTemplate(BaseModel):
    """Reusable tournament template shared by season calendar entries."""

    template_id: str = Field(min_length=3)
    tour_level: TourLevel
    category: str = Field(min_length=1)
    event_name: str = Field(min_length=1)
    region: str = Field(min_length=1)
    host_country: str = Field(min_length=3, max_length=3)
    main_draw_size: int = Field(gt=0, le=128)
    qualification_draw_size: int = Field(ge=0)
    seeds_count: int = Field(ge=0)
    qualifier_spots: int = Field(ge=0)
    wild_cards: int = Field(ge=0)
    byes: int = Field(ge=0)
    lucky_loser_rules: LuckyLoserRules
    point_distribution_ref: str | None = None
    point_distribution: TournamentPointDistribution | None = None
    event_duration_days: int = Field(gt=0)
    qualification_duration_days: int = Field(ge=0)
    preferred_week_type: str | None = None
    seasonal_grouping: str | None = None
    # Legacy aggregate retained for config compatibility. Canonical payout logic
    # must use the stage table + original currency below.
    prize_money: int = Field(default=0, ge=0)
    prize_money_currency: str | None = None
    prize_money_table: dict[str, int | None] = Field(default_factory=dict)
    prestige: float = Field(default=0.0, ge=0)
    duration_in_season_weeks: int = Field(default=1, ge=1)
    host_requirements: dict[str, object] = Field(default_factory=dict)
    category_specific_rules: dict[str, object] = Field(default_factory=dict)
    notes: str | None = None
    active: bool = True

    @model_validator(mode="after")
    def validate_point_distribution_source(self) -> "TournamentTemplate":
        if self.point_distribution_ref is None and self.point_distribution is None:
            raise ValueError(
                "TournamentTemplate requires point_distribution_ref or point_distribution"
            )
        if self.seeds_count > self.main_draw_size:
            raise ValueError("seeds_count cannot exceed main_draw_size")
        if self.qualifier_spots > self.main_draw_size:
            raise ValueError("qualifier_spots cannot exceed main_draw_size")
        if self.wild_cards > self.main_draw_size:
            raise ValueError("wild_cards cannot exceed main_draw_size")
        if self.byes > self.main_draw_size:
            raise ValueError("byes cannot exceed main_draw_size")
        self.prize_money_currency = _validate_prize_money_configuration(
            table=self.prize_money_table,
            currency=self.prize_money_currency,
        )
        return self


class TournamentTemplatesConfig(BaseModel):
    """Top-level template config payload."""

    templates: list[TournamentTemplate] = Field(min_length=1)


class SeasonCalendarValidationIssue(BaseModel):
    """Validation issue emitted by conservative calendar validation."""

    severity: Literal["warning", "error"]
    code: str
    message: str
    event_id: str | None = None
    field: str | None = None


class SeasonCalendarMetadata(BaseModel):
    """Metadata describing a season calendar build and its source inputs."""

    season: str
    season_start_calendar_year: int = Field(ge=1900, le=2100)
    season_start_year_week: int = Field(ge=1, le=61)
    total_season_weeks: int = 61
    event_count: int = Field(default=0, ge=0)
    build_seed: int | None = None
    build_fingerprint: str | None = None
    source_template_count: int = Field(default=0, ge=0)
    persistence_path: str | None = None
    dry_run: bool = True
    overwrite_existing: bool = False


class CalendarEvent(BaseModel):
    """Scheduled tournament event for a specific season week.

    This model is intentionally backward-compatible with the earlier MVP event shape
    (`week`, integer season, scheduled status) while carrying the canonical Season
    Week + Year Week fields for new season calendars.
    """

    model_config = ConfigDict(populate_by_name=True)

    event_id: str = Field(min_length=3)
    season: str | int
    season_week: int = Field(ge=1, le=61, validation_alias=AliasChoices("season_week", "week"))
    calendar_year: int | None = Field(default=None, ge=1900, le=2100)
    year_week: int | None = Field(default=None, ge=1, le=61)
    template_id: str = Field(min_length=3)
    event_name: str = ""
    category: str = ""
    tour_level: TourLevel | None = None
    host_country: str = Field(min_length=3, max_length=3)
    host_city: str | None = None
    region: str = Field(min_length=1)
    duration_in_season_weeks: int = Field(default=1, ge=1)
    start_season_week: int | None = Field(default=None, ge=1, le=61)
    end_season_week: int | None = Field(default=None, ge=1, le=61)
    status: SeasonCalendarEventStatus = "planned"
    main_draw_size: int = Field(default=1, ge=0, le=128)
    qualification_draw_size: int = Field(default=0, ge=0)
    seeds_count: int = Field(default=0, ge=0)
    qualifier_spots: int = Field(default=0, ge=0)
    wild_cards: int = Field(default=0, ge=0)
    byes: int = Field(default=0, ge=0)
    point_distribution_ref: str | None = None
    point_distribution: TournamentPointDistribution | None = None
    # Compatibility boundary: legacy editions entered the ranking pipeline.
    ranking_status: TournamentEditionRankingStatus = TournamentEditionRankingStatus.RANKED
    ranking_points_table: dict[str, Any] = Field(default_factory=dict)
    ranking_configuration_legacy: bool = True
    # Legacy aggregate retained for old calendar snapshots. Canonical prize-money
    # configuration is explicit, partial-capable and currency-bound.
    prize_money: int = Field(default=0, ge=0)
    prize_money_currency: str | None = None
    prize_money_table: dict[str, int | None] = Field(default_factory=dict)
    prestige: float = Field(default=0.0, ge=0)
    event_level_overrides: dict[str, Any] = Field(default_factory=dict)
    source_template_fingerprint: str | None = None
    template_snapshot_fingerprint: str | None = None
    calendar_fingerprint: str | None = None
    template_snapshot: dict[str, Any] = Field(default_factory=dict)

    # Legacy fields used by existing simulation services.
    start_day: str = "week_start"
    is_world_tour: bool = False
    is_elite_tour: bool = False
    cluster_id: str = "default"
    travel_group: str = "default"

    @computed_field
    @property
    def week(self) -> int:
        return self.season_week

    @computed_field
    @property
    def required_ranking_point_stages(self) -> list[str]:
        if POINTS_GEOMETRY_OVERRIDE_KEY in self.event_level_overrides:
            return list(self._versioned_point_stages())
        stages = self._main_draw_point_stages(self.main_draw_size)
        if self.qualification_draw_size > 0:
            rounds = max(1, ceil(log2(self.qualification_draw_size)))
            stages.append("qualification_winner")
            if rounds >= 2:
                stages.append("qualification_final")
            if rounds >= 3:
                stages.append("qualification_semifinal")
            if rounds >= 4:
                stages.append("qualification_round")
        return stages

    def _versioned_point_stages(self) -> tuple[str, ...]:
        if self.event_level_overrides[POINTS_GEOMETRY_OVERRIDE_KEY] != CLASSIC_SECTION_POINTS_GEOMETRY_V1:
            raise ValueError("Unknown ranking points geometry version")
        if self.ranking_configuration_legacy:
            raise ValueError("Versioned ranking points geometry requires explicit Edition awards")
        return classic_section_point_stages(
            main_entrants=self.main_draw_size,
            qualification_entrants=self.qualification_draw_size,
            qualifier_spots=self.qualifier_spots,
            main_wild_cards=self.wild_cards,
            main_byes=self.byes,
        )

    @computed_field
    @property
    def missing_required_point_stages(self) -> list[str]:
        if POINTS_GEOMETRY_OVERRIDE_KEY in self.event_level_overrides:
            # Even a model_copy that bypassed construction must not turn a
            # malformed versioned configuration into a complete table.
            stages = self._versioned_point_stages()
            if self.ranking_status == TournamentEditionRankingStatus.UNRANKED:
                return []
            return [stage for stage in stages if not self._valid_point(self.ranking_points_table.get(stage))]
        if self.ranking_status == TournamentEditionRankingStatus.UNRANKED:
            return []
        # Legacy records had no Edition fields and resolved their ranking table via
        # the pre-V1 points pipeline. Preserve that behavior at the read boundary;
        # every newly built/edited Edition persists both fields explicitly.
        if self.ranking_configuration_legacy:
            return []
        return [stage for stage in self.required_ranking_point_stages if not self._valid_point(self.ranking_points_table.get(stage))]

    @computed_field
    @property
    def points_table_complete(self) -> bool:
        if POINTS_GEOMETRY_OVERRIDE_KEY in self.event_level_overrides:
            return not self.missing_required_point_stages
        return self.ranking_status == TournamentEditionRankingStatus.UNRANKED or not self.missing_required_point_stages

    @staticmethod
    def _valid_point(value: Any) -> bool:
        return isinstance(value, int) and not isinstance(value, bool) and value >= 0

    @staticmethod
    def _main_draw_point_stages(draw_size: int) -> list[str]:
        stages = ["champion"]
        if draw_size >= 2:
            stages.append("finalist")
        if draw_size >= 4:
            stages.append("semifinal")
        if draw_size >= 8:
            stages.append("quarterfinal")
        for size, stage in ((16, "round_of_16"), (32, "round_of_32"), (64, "round_of_64"), (128, "round_of_128")):
            if draw_size >= size:
                stages.append(stage)
        return stages

    @model_validator(mode="after")
    def normalize_event(self) -> "CalendarEvent":
        if "ranking_configuration_legacy" not in self.model_fields_set and ({"ranking_status", "ranking_points_table"} & self.model_fields_set):
            self.ranking_configuration_legacy = False
        if POINTS_GEOMETRY_OVERRIDE_KEY in self.event_level_overrides:
            # Reject unknown/invalid opt-in before storing or projecting it.
            self._versioned_point_stages()
        if self.start_season_week is None:
            self.start_season_week = self.season_week
        if self.end_season_week is None:
            self.end_season_week = self.start_season_week + self.duration_in_season_weeks - 1
        if self.tour_level == "WORLD_TOUR":
            self.is_world_tour = True
            self.is_elite_tour = False
        elif self.tour_level == "ELITE_TOUR":
            self.is_elite_tour = True
            self.is_world_tour = False
        elif self.is_world_tour and not self.is_elite_tour:
            self.tour_level = "WORLD_TOUR"
        elif self.is_elite_tour and not self.is_world_tour:
            self.tour_level = "ELITE_TOUR"
        self.prize_money_currency = _validate_prize_money_configuration(
            table=self.prize_money_table,
            currency=self.prize_money_currency,
        )
        return self


SeasonCalendarEvent = CalendarEvent


class SeasonCalendar(BaseModel):
    """Season calendar that supports parallel events across tours."""

    season: str | int
    events: list[SeasonCalendarEvent] = Field(default_factory=list)
    metadata: SeasonCalendarMetadata | None = None
    validation_warnings: list[SeasonCalendarValidationIssue] = Field(default_factory=list)
    validation_errors: list[SeasonCalendarValidationIssue] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_season_consistency(self) -> "SeasonCalendar":
        seen_event_ids: set[str] = set()
        for event in self.events:
            if str(event.season) != str(self.season):
                raise ValueError("All calendar events must match SeasonCalendar.season")
            if event.event_id in seen_event_ids:
                raise ValueError(f"Duplicate event_id in calendar: {event.event_id}")
            seen_event_ids.add(event.event_id)
        return self


class SeasonCalendarBuildRequest(BaseModel):
    """Request payload for deterministic first-season calendar builds."""

    seed: int = 12345
    dry_run: bool = True
    overwrite_existing: bool = False
    season_start_calendar_year: int = Field(default=2000, ge=1900, le=2100)
    season_start_year_week: int = Field(default=37, ge=1, le=61)
    include_inactive_templates: bool = False
    max_events: int | None = Field(default=None, ge=1, le=1000)


class SeasonCalendarBuildSummary(BaseModel):
    """Small response summary for UI cards and tests."""

    event_count: int = 0
    season_weeks_used: int = 0
    first_event_week: int | None = None
    last_event_week: int | None = None
    world_tour_events: int = 0
    elite_tour_events: int = 0
    validation_warning_count: int = 0
    validation_error_count: int = 0
    persisted: bool = False
    calendar_exists: bool = False


class SeasonTemplateSlotValidationPreview(BaseModel):
    template_id: str | None = None
    template_exists: bool | None = None
    status: Literal["clean", "warnings", "errors"] | None = None
    error_count: int = Field(default=0, ge=0)
    warning_count: int = Field(default=0, ge=0)
    issue_count: int = Field(default=0, ge=0)
    issue_codes: list[str] = Field(default_factory=list)
    error_codes: list[str] = Field(default_factory=list)
    warning_codes: list[str] = Field(default_factory=list)
    read_only: bool = True




class SeasonTemplateSlotConflictPreview(BaseModel):
    template_id: str | None = None
    template_exists: bool | None = None
    status: Literal["clean", "warnings", "info"] | None = None
    warning_count: int = Field(default=0, ge=0)
    info_count: int = Field(default=0, ge=0)
    conflict_count: int = Field(default=0, ge=0)
    conflict_codes: list[str] = Field(default_factory=list)
    warning_codes: list[str] = Field(default_factory=list)
    info_codes: list[str] = Field(default_factory=list)
    busiest_week: int | None = None
    busiest_week_slot_count: int | None = None
    read_only: bool = True


class SeasonTemplateConflictDiagnosticsOverview(BaseModel):
    selected_report_available: bool = False
    selected_status: str | None = None
    selected_conflict_count: int = 0
    preflight_preview_available: bool = False
    preflight_summary_available: bool = False
    preflight_status: str | None = None
    preflight_conflict_count: int = 0
    dry_run_preview_available: bool = False
    dry_run_summary_available: bool = False
    dry_run_status: str | None = None
    dry_run_conflict_count: int = 0
    mutation_behavior: str = "unavailable"
    blocking_behavior: str = "non_blocking"
    read_only: bool = True
    non_blocking: bool = True

class SeasonBuilderPreflightRequest(BaseModel):
    target_season_label: str = Field(min_length=1, max_length=32)
    source_type: str = Field(min_length=1, max_length=64)
    source_template_id: str | None = Field(default=None, min_length=1, max_length=128)
    overwrite_policy: str | None = Field(default=None, min_length=1, max_length=64)
    requested_by: str | None = Field(default=None, min_length=1, max_length=128)


class SeasonBuilderPreflightResponse(BaseModel):
    can_build: bool = False
    target_season_label: str
    source_type: str
    source_template_id: str | None = None
    preflight_fingerprint: str
    reviewed_diff_id: str
    target_calendar_exists: bool | None = None
    target_event_count: int | None = None
    source_resolved: bool = False
    source_summary: dict[str, Any] = Field(default_factory=dict)
    authoritative_diff_summary: dict[str, Any] = Field(default_factory=dict)
    template_slot_validation_preview: SeasonTemplateSlotValidationPreview | None = None
    template_slot_conflict_preview: SeasonTemplateSlotConflictPreview | None = None
    template_conflict_diagnostics_overview: SeasonTemplateConflictDiagnosticsOverview | None = None
    validation_warnings: list[str] = Field(default_factory=list)
    validation_errors: list[str] = Field(default_factory=list)
    audit_preview: dict[str, Any] = Field(default_factory=dict)


class SeasonBuilderDryRunBuildRequest(BaseModel):
    target_season_label: str = Field(min_length=1, max_length=32)
    source_type: str = Field(min_length=1, max_length=64)
    source_template_id: str | None = Field(default=None, min_length=1, max_length=128)
    overwrite_policy: str | None = Field(default=None, min_length=1, max_length=64)
    preflight_fingerprint: str
    reviewed_diff_id: str
    requested_by: str | None = Field(default=None, min_length=1, max_length=128)
    audit_reason: str | None = None
    explicit_confirmation: str | None = None
    mutation_scope: str | None = None


class SeasonBuilderDryRunBuildResponse(BaseModel):
    command: str = "season_builder_dry_run_build"
    enabled: bool = False
    can_execute: bool = False
    can_mutate: bool = False
    target_season_label: str
    source_type: str
    source_template_id: str | None = None
    overwrite_policy: str | None = None
    preflight_fingerprint: str
    reviewed_diff_id: str
    template_slot_validation_preview: SeasonTemplateSlotValidationPreview | None = None
    template_slot_conflict_preview: SeasonTemplateSlotConflictPreview | None = None
    template_conflict_diagnostics_overview: SeasonTemplateConflictDiagnosticsOverview | None = None
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)
    audit_preview: dict[str, Any] = Field(default_factory=dict)
    generation_design_preview: dict[str, Any] = Field(default_factory=dict)
    candidate_event_contract_preview: dict[str, Any] = Field(default_factory=dict)
    conflict_contract_preview: dict[str, Any] = Field(default_factory=dict)
    dry_run_result_contract_preview: dict[str, Any] = Field(default_factory=dict)
    dry_run_result_preview: dict[str, Any] = Field(default_factory=dict)
    message: str = (
        "Dry-run build command contract exists, but execution is disabled in this phase."
    )


class SeasonBuilderFutureApplyRequestValidationPreviewRequest(BaseModel):
    target_season_label: str = Field(min_length=1, max_length=32)
    source_type: str = Field(min_length=1, max_length=64)
    source_template_id: str | None = Field(default=None, min_length=1, max_length=128)
    overwrite_policy: str | None = Field(default=None, min_length=1, max_length=64)
    preflight_fingerprint: str | None = None
    reviewed_diff_id: str | None = None
    requested_candidate_identity_reference_id: str | None = None
    requested_candidate_identity_fingerprint: str | None = None
    requested_candidate_identity_reference_type: str | None = None
    requested_by: str | None = Field(default=None, min_length=1, max_length=128)
    audit_reason: str | None = None
    explicit_confirmation: str | None = None
    mutation_scope: str | None = None


class SeasonBuilderFutureApplyRequestValidationPreviewResponse(BaseModel):
    enabled: bool = False
    can_execute: bool = False
    can_mutate: bool = False
    target_season_label: str
    source_type: str
    source_template_id: str | None = None
    overwrite_policy: str | None = None
    future_apply_reference_contract: dict[str, Any] = Field(default_factory=dict)
    future_apply_request_validation_preview: dict[str, Any] = Field(default_factory=dict)
    create_only_apply_audit_metadata_preview: dict[str, Any] = Field(default_factory=dict)
    create_only_apply_execution_preflight_preview: dict[str, Any] = Field(default_factory=dict)
    disabled_execution_contract_summary: dict[str, Any] = Field(default_factory=dict)
    final_guarded_apply_readiness_checklist: dict[str, Any] = Field(default_factory=dict)
    guarded_apply_execution_gate_specification: dict[str, Any] = Field(default_factory=dict)
    future_apply_execution_boundary_contract: dict[str, Any] = Field(default_factory=dict)
    future_apply_execution_decision_summary: dict[str, Any] = Field(default_factory=dict)
    audit_preview: dict[str, Any] = Field(default_factory=dict)


class SeasonBuilderApplyCommandContractRequest(BaseModel):
    target_season_label: str = Field(min_length=1, max_length=32)
    source_type: str = Field(min_length=1, max_length=64)
    source_template_id: str | None = Field(default=None, min_length=1, max_length=128)
    overwrite_policy: str | None = Field(default=None, min_length=1, max_length=64)
    preflight_fingerprint: str
    reviewed_diff_id: str
    dry_run_result_fingerprint: str
    dry_run_result_id: str
    requested_by: str | None = Field(default=None, min_length=1, max_length=128)
    audit_reason: str | None = None
    explicit_confirmation: str | None = None
    mutation_scope: str | None = None


class SeasonBuilderApplyCommandContractResponse(BaseModel):
    command: str = "season_builder_apply_command"
    enabled: bool = False
    can_execute: bool = False
    can_mutate: bool = False
    target_season_label: str
    source_type: str
    source_template_id: str | None = None
    overwrite_policy: str | None = None
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)
    audit_preview: dict[str, Any] = Field(default_factory=dict)
    audit_trail_contract_preview: dict[str, Any] = Field(default_factory=dict)
    safety_gate_contract_preview: dict[str, Any] = Field(default_factory=dict)
    required_identity: dict[str, Any] = Field(default_factory=dict)
    required_audit_metadata: dict[str, Any] = Field(default_factory=dict)
    message: str = "Apply command contract exists, but execution is disabled in this phase."




class SeasonBuilderApplyCreateOnlyCommandRequest(BaseModel):
    target_season_label: str = Field(min_length=1, max_length=32)
    source_type: str = Field(min_length=1, max_length=64)
    source_template_id: str | None = Field(default=None, min_length=1, max_length=128)
    overwrite_policy: str | None = Field(default=None, min_length=1, max_length=64)
    preflight_fingerprint: str
    reviewed_diff_id: str
    dry_run_result_fingerprint: str
    dry_run_result_id: str
    requested_candidate_identity_reference_id: str
    requested_candidate_identity_fingerprint: str
    requested_candidate_identity_reference_type: str
    requested_by: str
    audit_reason: str
    explicit_confirmation: str
    mutation_scope: str


class SeasonBuilderApplyCreateOnlyReadinessRequest(BaseModel):
    target_season_label: str = Field(min_length=1, max_length=32)
    source_type: str = Field(min_length=1, max_length=64)
    source_template_id: str | None = Field(default=None, min_length=1, max_length=128)
    overwrite_policy: str | None = Field(default=None, min_length=1, max_length=64)
    preflight_fingerprint: str
    reviewed_diff_id: str
    dry_run_result_fingerprint: str
    dry_run_result_id: str
    requested_by: str
    audit_reason: str
    explicit_confirmation: str
    mutation_scope: str


class SeasonBuilderApplyCreateOnlyCommandResponse(BaseModel):
    command: str = "season_builder_apply_create_only"
    enabled: bool = False
    can_execute: bool = False
    can_mutate: bool = False
    applied: bool = False
    target_season_label: str
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)
    created_calendar_summary: dict[str, Any] = Field(default_factory=dict)
    created_event_preview: list[dict[str, Any]] = Field(default_factory=list)
    created_calendar_identity: dict[str, Any] = Field(default_factory=dict)
    created_calendar_validation_preview: dict[str, Any] = Field(default_factory=dict)
    apply_gate_summary: dict[str, Any] = Field(default_factory=dict)
    applied_event_count: int = 0
    dry_run_identity: dict[str, Any] = Field(default_factory=dict)
    audit_preview: dict[str, Any] = Field(default_factory=dict)
    audit_record_id: str | None = None
    audit_persisted: bool = False
    audit_persistence_status: str = "not_attempted"
    audit_record_fingerprint: str | None = None
    audit_storage_summary: dict[str, Any] = Field(default_factory=dict)
    message: str


class SeasonBuilderApplyCreateOnlyReadinessResponse(BaseModel):
    command: str = "season_builder_apply_create_only_readiness"
    enabled: bool = True
    can_execute_apply: bool = False
    can_mutate: bool = False
    would_create_calendar: bool = False
    service_insert_applicable: bool = False
    target_season_label: str
    validation_errors: list[str] = Field(default_factory=list)
    validation_warnings: list[str] = Field(default_factory=list)
    apply_gate_summary: dict[str, Any] = Field(default_factory=dict)
    dry_run_identity: dict[str, Any] = Field(default_factory=dict)
    candidate_summary: dict[str, Any] = Field(default_factory=dict)
    audit_preview: dict[str, Any] = Field(default_factory=dict)
    message: str



class SeasonCalendarValidationIssueV2(BaseModel):
    """Detailed validation issue emitted by post-create calendar checks."""

    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    event_id: str | None = None
    field: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)


class SeasonCalendarValidationIssueCodeMetadata(BaseModel):
    """Stable metadata describing a validation issue code."""

    code: str
    severity: Literal["error", "warning", "info"]
    title: str
    description: str
    field: str | None = None
    read_only: bool = True


class SeasonCalendarValidationIssueCodeRegistryResponse(BaseModel):
    """Read-only registry response for stable validation issue code documentation."""

    codes: list[SeasonCalendarValidationIssueCodeMetadata] = Field(default_factory=list)
    code_count: int = Field(default=0, ge=0)
    read_only: bool = True
    message: str


class SeasonCalendarValidationSummary(BaseModel):
    """Aggregated read-only validation summary for a persisted season calendar."""

    status: Literal["clean", "warnings", "errors"] = "clean"
    error_count: int = Field(default=0, ge=0)
    warning_count: int = Field(default=0, ge=0)
    info_count: int = Field(default=0, ge=0)
    event_count: int = Field(default=0, ge=0)
    first_season_week: int | None = None
    last_season_week: int | None = None
    categories: dict[str, Any] = Field(default_factory=dict)
    tour_levels: dict[str, Any] = Field(default_factory=dict)
    host_countries: dict[str, Any] = Field(default_factory=dict)


class SeasonCalendarValidationResponse(BaseModel):
    """Response payload for read-only persisted season calendar validation."""

    season: str
    calendar_exists: bool = False
    validation_summary: SeasonCalendarValidationSummary
    issues: list[SeasonCalendarValidationIssueV2] = Field(default_factory=list)
    read_only: bool = True
    message: str


class SeasonCalendarBuildResult(BaseModel):
    """Calendar build/read response returned by Admin Seasons endpoints."""

    calendar: SeasonCalendar | None = None
    summary: SeasonCalendarBuildSummary
    metadata: SeasonCalendarMetadata | None = None
    validation_warnings: list[SeasonCalendarValidationIssue] = Field(default_factory=list)
    validation_errors: list[SeasonCalendarValidationIssue] = Field(default_factory=list)
