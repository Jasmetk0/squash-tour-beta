"""Opt-in native automatic Entry for multiple owned generated Editions."""

from bisect import bisect_left
from dataclasses import dataclass
from functools import partial
from typing import ClassVar, Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_entry_validation import NativeEntryResolution
from beta_engine.application.native_entry_portfolio_slot import (
    USE_FROZEN_FINGERPRINT, NativeEntrySchedule, freeze_calendar_entry_slot, resolve_native_portfolio_slot,
    origin_submissions, resolve_origin_submissions, resolve_calendar_entry_field,
)
from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, SeededOpeningEvent
from beta_engine.domain.canonical_records import canonical_bytes
from beta_engine.domain.entries.engine import EntryEngine
from beta_engine.domain.entries.models import EntryTarget
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarEditionAuthority
from beta_engine.domain.tournaments.entry_timing_template import EntryTimingTemplateProjection
from beta_engine.domain.tournaments.phase_rankings import PhaseRankingTemplate
from beta_engine.experiment_gen2 import native_phase_rankings
from beta_engine.domain.tournaments.configured_qmain import (
    SYNTHETIC_WC_OVERRIDE, PADDED_BINDING_SCHEMA, PADDED_SOURCE_SCHEMA, PADDED_TEMPLATE,
    CROSS_BINDING_SCHEMA, CROSS_SOURCE_SCHEMA, CROSS_TEMPLATE, PaddedConfiguredQMainGeometry,
    EXPLICIT_SCHEDULE_KEY, EXPLICIT_SCHEDULE_VERSION,
    GENERAL_GEOMETRY_KEY, GENERAL_GEOMETRY_VERSION, GeneralConfiguredQMainGeometry, SEED_RULE_KEY, VALIDITY_KEY,
    REVIEWED_MAIN_WC_OVERRIDE, REVIEWED_QUALIFICATION_WC_OVERRIDE,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, PrestartEntryTiming, entry_window_at, resolve_entry_timing,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.main_reservation_offer import MainReservationOffer, reservation_scope, reservation_plan
from beta_engine.domain.tournaments.main_reservation_release import MainReservationRelease
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.domain.tournaments.entry_portfolio import (
    ClosedEntryList,
    EntryPortfolioResult,
    EntryPreference,
    close_entry_lists,
    entry_list_fingerprint,
)
from beta_engine.domain.tournaments.entry_template import (
    entry_template_from_event_snapshot,
)
from beta_engine.domain.tournaments.public_entry_forecast import (
    PublicEntryForecastPolicy,
)
from beta_engine.domain.tournaments.draw_input_authority import QualificationSeedRule
from beta_engine.domain.tournaments.ranking_snapshot_authority import (
    TournamentRankingSnapshotAuthority,
)
from beta_engine.experiment_gen2 import native_auto_entry as legacy
from beta_engine.experiment_gen2 import entry_evidence, history_lookup, native_entry_lock, native_qmain
from beta_engine.experiment_gen2.ordinary_template_carry import archived_specs, has_archived_main, reconstruct_main
from beta_engine.experiment_gen2.native_finals_reservation import (
    NativeFinalsReservation, BLOCKER as FINALS_BLOCKER, CHRONOLOGICAL_ORDER,
)
from beta_engine.experiment_gen2.edition_promotion import _announced, _planned_edition
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.native_commitment_review import (
    ReviewedTransfer,
    reviewed_transfer,
)
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    SyntheticInitialWildCards, ReviewedInitialMainWildCards, ReviewedInitialQualificationWildCards,
    ReviewedInitialWildCardFieldPositions,
    initial_wild_cards, initial_qualification_wild_cards,
    remaining_reviewed_reserves,
)

SCOPE = "native_entry_portfolio_edition.v1"
PADDED_KIND = "native_entry_portfolio_edition.v2"
CROSS_KIND = "native_entry_portfolio_edition.v3"
EXPLICIT_KIND = "native_entry_portfolio_edition.v4"
GENERAL_KIND = "native_entry_portfolio_edition.v5"
REVIEWED_WC_KIND = "native_entry_portfolio_edition.v6"
REVIEWED_Q_WC_KIND = "native_entry_portfolio_edition.v7"
FAX_V03_PORTFOLIO_KIND = "native_entry_portfolio_edition.v8"
SEEDED_KIND = "native_entry_portfolio_edition.v9"
OPENING_KIND = "native_entry_portfolio_edition.v10"
SEEDED_OPENING_KIND = "native_entry_portfolio_edition.v11"
PHASE_KIND = "native_entry_portfolio_edition.v12"
SEEDED_PHASE_KIND = "native_entry_portfolio_edition.v13"
RESERVED_PHASE_KIND = "native_entry_portfolio_edition.v14"
SCHEMA = "native_entry_portfolio_slot.v1"
POLICY = "native-reviewed-portfolio.v1"
CONCRETE_AVAILABILITY = "concrete-same-venue-slots.v1"
FORECAST_SCHEMA = "native_entry_portfolio_slot.v2"
FORECAST_POLICY = "native-reviewed-portfolio-public-forecast.v1"
COMMAND_SCHEMAS = (SCHEMA, FORECAST_SCHEMA, native_entry_lock.SCHEMA)


class PortfolioEdition(legacy.AutoQMainSpec):
    # This lifecycle schedules and announces before Entry, even if the
    # edition belongs to a later season. Standalone manual Q/Main retains
    # its narrower reviewed same-season admission.
    allows_prior_season_announcement: ClassVar[bool] = True
    schema_version: Literal["native_entry_portfolio_edition.v1"]
    decision_slots_per_week: StrictInt = Field(default=1, ge=1, le=8)
    forecast_policy: PublicEntryForecastPolicy | None = Field(default=None, exclude_if=lambda value: value is None)
    site_id: str | None = Field(default=None, min_length=1, max_length=120, exclude_if=lambda value: value is None)

    availability_policy: Literal["concrete-same-venue-slots.v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    reviewed_transfers: tuple[ReviewedTransfer, ...] = Field(default=(), exclude_if=lambda value: not value)
    synthetic_initial_wild_cards: SyntheticInitialWildCards | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )

    @property
    def first_play(self):
        return self.week

    def dates(self):
        return resolve_entry_timing(self.entry_timing, self.first_play)

    @property
    def initial_main_wild_cards(self):
        return self.synthetic_initial_wild_cards

    @property
    def initial_qualification_wild_cards(self):
        return None

    @property
    def wild_card_slots(self):
        return 1 if self.synthetic_initial_wild_cards is not None else 0

    def source_event(self):
        event = super().source_event()
        if self.synthetic_initial_wild_cards is not None:
            event = event.model_copy(update={
                "wild_cards": self.wild_card_slots,
                "event_level_overrides": {**event.event_level_overrides, SYNTHETIC_WC_OVERRIDE: self.wild_card_slots},
            })
        return event

    @model_validator(mode="after")
    def check_entry_timing(self):
        if self.synthetic_initial_wild_cards is not None and (
                self.cross_week or self.shape.main_entrants != 4 or not self.edition_id.startswith("synthetic-")
        ):
            raise ValueError("Explicit initial WC/RWC only supports the generated same-week four-player Main Draw")
        if self.wild_card_slots and self.forecast_policy is not None:
            # Neither signed experimental forecast establishes how a reviewed
            # initial WC availability list becomes public to players.
            raise ValueError("Synthetic initial WC/RWC and Entry forecasting require separate package proofs")
        dates = self.dates()
        ids = tuple(row.from_edition_id for row in self.reviewed_transfers)
        if (ids != tuple(sorted(set(ids))) or (ids and self.availability_policy != CONCRETE_AVAILABILITY)):
            raise ValueError("Reviewed transfers require exact unique sources and the explicit availability policy")
        if (
            (not self.requires_opening_notice and self.announcement_week.ordinal < 1)
            or self.announcement_week.ordinal + 1 > dates["main_open"].ordinal
            or self.draw_week.calendar != self.week.calendar
            or dates["qualification_close"].ordinal >= self.draw_week.ordinal
            or dates["final_commitment"] != dates["qualification_close"]
            or self.draw_week.ordinal >= self.first_play.ordinal
            or (self.entry_timing.ranking_publication_override is not None
                and self.entry_timing.ranking_publication_override.ordinal > dates["main_close"].ordinal)
        ):
            raise ValueError("Portfolio requires reviewed notice, entry, commitment, draw and play chronology")
        return self


class PaddedPortfolioEdition(PortfolioEdition):
    """Reuse the already executable padded Q/Main shape in automatic Entry."""

    source_schema: ClassVar[str] = PADDED_SOURCE_SCHEMA
    binding_schema: ClassVar[str] = PADDED_BINDING_SCHEMA
    template_id: ClassVar[str] = PADDED_TEMPLATE
    schema_version: Literal["native_entry_portfolio_edition.v2"]
    geometry: PaddedConfiguredQMainGeometry


class CrossWeekPortfolioEdition(PortfolioEdition):
    """The existing reviewed consecutive W52 Q→Main shape, with automatic Entry."""

    cross_week: ClassVar[bool] = True
    source_schema: ClassVar[str] = CROSS_SOURCE_SCHEMA
    binding_schema: ClassVar[str] = CROSS_BINDING_SCHEMA
    template_id: ClassVar[str] = CROSS_TEMPLATE
    schema_version: Literal["native_entry_portfolio_edition.v3"]
    qualification_week: RunWeekPosition

    @property
    def first_play(self):
        return self.qualification_week

    def schedule(self):
        return native_qmain.CrossWeekNativeQMainSpec.schedule(self)


class ExplicitSchedulePortfolioEdition(PortfolioEdition):
    """Owned round positions, including Main rounds across several weeks."""

    cross_week: ClassVar[bool] = True
    source_schema: ClassVar[str] = CROSS_SOURCE_SCHEMA
    binding_schema: ClassVar[str] = CROSS_BINDING_SCHEMA
    template_id: ClassVar[str] = CROSS_TEMPLATE
    schema_version: Literal["native_entry_portfolio_edition.v4"]
    permits_same_week: ClassVar[bool] = False
    round_schedule: KnockoutRunSchedule

    @property
    def qualification_week(self):
        return self.round_schedule.qualification[0].week

    @property
    def first_play(self):
        return self.qualification_week

    def schedule(self):
        schedule = self.round_schedule
        if (
            schedule.calendar != self.week.calendar
            or not schedule.qualification
            or schedule.main[-1].week != self.week
            or (not self.permits_same_week and schedule.qualification[0].week.ordinal >= self.week.ordinal)
            or self.announcement_week.ordinal >= schedule.qualification[0].week.ordinal
            or tuple(row.slot for row in schedule.qualification) != self.qualification_slots
            or tuple(row.slot for row in schedule.main) != self.main_slots
        ):
            raise ValueError("Explicit multi-week schedule must match its owned first/last dates and exact slots")
        schedule.validate_capacities(
            main_capacity=self.shape.main_capacity,
            qualification_capacities=(self.shape.qualification_section_capacity,) * self.shape.qualifier_spots,
        )
        return schedule

    def source_event(self):
        base = super().source_event()
        return base.model_copy(update={"event_level_overrides": {
            **base.event_level_overrides, EXPLICIT_SCHEDULE_KEY: EXPLICIT_SCHEDULE_VERSION,
        }})


class GeneralSchedulePortfolioEdition(ExplicitSchedulePortfolioEdition):
    """General full Q/Main shapes using the explicit round position ledger."""

    schema_version: Literal["native_entry_portfolio_edition.v5"]
    geometry: GeneralConfiguredQMainGeometry
    result_validity_weeks: int | None = Field(default=None, ge=1, exclude_if=lambda v: v is None)
    main_release: MainReservationRelease | None = Field(default=None, exclude_if=lambda v: v is None)
    main_offer: MainReservationOffer | None = Field(default=None, exclude_if=lambda v: v is None)
    permits_same_week: ClassVar[bool] = True
    portfolio_order_policy: Literal["terminal_week_then_edition_id.v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )

    @model_validator(mode="after")
    def check_main_release(self):
        scope = reservation_scope(self)
        if scope is None:
            return self
        template = scope.template
        if (self.schema_version != GENERAL_KIND or self.availability_policy != CONCRETE_AVAILABILITY
                or self.edition_id != scope.edition.edition_id
                or self.synthetic_initial_wild_cards is not None or template.main_wild_cards
                or self.geometry.main_entrants != template.main_entrants
                or self.geometry.main_seed_count != template.main_seeds
                or self.geometry.qualification_entrants != sum(template.qualification_sections)
                or self.geometry.qualifier_spots != len(template.qualification_sections)):
            raise ValueError("NATIVE_MAIN_RELEASE_GEOMETRY")
        return self

    def source_event(self):
        from beta_engine.domain.rankings.points import (
            CLASSIC_SECTION_POINTS_GEOMETRY_V1, POINTS_GEOMETRY_OVERRIDE_KEY,
        )

        base = super().source_event()
        return base.model_copy(update={"event_level_overrides": {
            **base.event_level_overrides, GENERAL_GEOMETRY_KEY: GENERAL_GEOMETRY_VERSION,
            POINTS_GEOMETRY_OVERRIDE_KEY: CLASSIC_SECTION_POINTS_GEOMETRY_V1,
            **({VALIDITY_KEY: self.result_validity_weeks} if self.result_validity_weeks is not None else {}),
        }})


class PhasePortfolioEdition(GeneralSchedulePortfolioEdition):
    """Native ordinary cutoffs and seeds pinned to independently dated publications."""

    schema_version: Literal["native_entry_portfolio_edition.v12"]
    reviewed_places: ClassVar[bool] = False
    phase_policy: PhaseRankingTemplate
    phase_timing: EntryTimingTemplateProjection

    @model_validator(mode="after")
    def check_phase_source(self):
        timing, _ = native_phase_rankings.resolve_phase_dates(self.phase_policy, self.phase_timing)
        dates = self.phase_timing.nominal_ordinals
        if (self.phase_timing.edition.edition_id != self.edition_id
                or self.phase_timing.first_play != self.first_play or timing != self.entry_timing
                or self.round_schedule.fingerprint != self.phase_timing.edition.schedule_fingerprint
                or self.announcement_week.ordinal != dates.announcement or self.draw_week.ordinal != dates.draw
                or dates.final_commitment != dates.qualification_close
                or self.phase_policy.requires_reviewed_places != self.reviewed_places
                or (self.wild_card_slots and not self.reviewed_places)
                or self.forecast_policy is not None):
            raise ValueError("PHASE_RANKING_SOURCE_MISMATCH")
        return self


class OpeningPortfolioEdition(GeneralSchedulePortfolioEdition):
    """The original notice owns the full window. Entry timing schedules its live suffix."""

    schema_version: Literal["native_entry_portfolio_edition.v10"]
    requires_opening_notice: ClassVar[bool] = True
    announcement_week: PrestartWeek
    draw_week: RunWeekPosition | PrestartWeek
    opening_notice: OpeningNoticeSource
    entry_timing: EditionEntryTiming | PrestartEntryTiming

    @model_validator(mode="after")
    def check_opening(self):
        timing = self.opening_notice.timing
        expected = self.opening_notice.resolved_dates(self.first_play)
        live = self.dates()
        commitment = self.opening_notice.commitment
        if commitment and commitment.slot != self.decision_slots_per_week:
            raise ValueError("OPENING_COMMITMENT_POSITION")
        if self.opening_notice.prior is not None:
            if (self.entry_timing != timing
                    or any(s.slot > self.decision_slots_per_week for s in self.opening_notice.archived_slots)):
                raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")
        elif isinstance(self.entry_timing, PrestartEntryTiming):
            raise ValueError("OPENING_HISTORICAL_PUBLICATION_REQUIRED")
        elif self.opening_notice.archived_main:
            if (live["main_open"].ordinal != 0
                    or any(s.slot > self.decision_slots_per_week for s in self.opening_notice.archived_main)):
                raise ValueError("OPENING_ARCHIVED_MAIN_SCOPE")
            expected["main_open"] = live["main_open"]
        if (self.opening_notice.event_id != self.edition_id
                or self.announcement_week != timing.announcement or self.draw_week != timing.draw
                or any(live[k] != v for k, v in expected.items() if k not in ("draw", "announcement"))
                or self.forecast_policy
                # v11 uses the ordinary signed transfer checks in check_entry_timing
                # and EntryPortfolio. Keep the original v10 scope unchanged.
                or (self.schema_version == OPENING_KIND and (self.availability_policy or self.reviewed_transfers))
                or self.portfolio_order_policy):
            raise ValueError("Opening notice requires its exact ordinary live Entry window")
        return self

    def bound_notice(self, owner):
        return self.opening_notice.bind(
            run_id=owner.run_id, branch_id=owner.branch_id, event_id=self.edition_id,
            version=self.fingerprint, play=self.first_play,
        )

    def _opening_event(self):
        return self.opening_notice

    def source_event(self):
        base = super().source_event()
        return base.model_copy(update={"event_level_overrides": {
            **base.event_level_overrides, "synthetic_opening_notice": self._opening_event().model_dump_json(),
        }})


class ReviewedMainWildCardPortfolioEdition(GeneralSchedulePortfolioEdition):
    """General dated geometry with explicit Main WC/RWC evidence."""

    schema_version: Literal["native_entry_portfolio_edition.v6"]
    reviewed_initial_main_wild_cards: ReviewedInitialMainWildCards

    @property
    def initial_main_wild_cards(self):
        return self.reviewed_initial_main_wild_cards

    @property
    def wild_card_slots(self):
        config = self.reviewed_initial_main_wild_cards
        return len(config.nominees) if config is not None else 0

    @model_validator(mode="after")
    def check_reviewed_main_wild_cards(self):
        if self.synthetic_initial_wild_cards is not None:
            raise ValueError("General reviewed Main WC cannot mix legacy synthetic nominations")
        if self.wild_card_slots >= self.shape.main_entrants - self.shape.qualifier_spots:
            raise ValueError("General reviewed Main WC must leave at least one direct Main slot")
        return self

    def source_event(self):
        base = super().source_event()
        if not self.wild_card_slots:
            return base
        return base.model_copy(update={
            "wild_cards": self.wild_card_slots,
            "event_level_overrides": {
                **base.event_level_overrides, REVIEWED_MAIN_WC_OVERRIDE: self.wild_card_slots,
            },
        })


class ReviewedQualificationWildCardPortfolioEdition(ReviewedMainWildCardPortfolioEdition):
    """General binary Q sections with explicit Q WC and optional Main WC."""

    schema_version: Literal["native_entry_portfolio_edition.v7"]
    reviewed_initial_main_wild_cards: ReviewedInitialMainWildCards | ReviewedInitialWildCardFieldPositions | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    reviewed_initial_qualification_wild_cards: ReviewedInitialQualificationWildCards | ReviewedInitialWildCardFieldPositions

    @property
    def initial_qualification_wild_cards(self):
        return self.reviewed_initial_qualification_wild_cards

    @model_validator(mode="after")
    def check_reviewed_qualification_wild_cards(self):
        main = self.initial_main_wild_cards
        if isinstance(main, ReviewedInitialWildCardFieldPositions) and main.explicitly_unavailable:
            raise ValueError("Main WC ordinal review cannot imply a withdrawal")
        if (len(self.initial_qualification_wild_cards.nominees) > self.shape.qualification_entrants
                or self.shape.draw_input_schema != "tournament_draw_input_authority.v3"):
            raise ValueError("Reviewed Qualification WC requires full binary Q sections and exact capacity")
        if self.forecast_policy is not None:
            raise ValueError("Reviewed Qualification WC and Entry forecasting require separate package proofs")
        return self

    def source_event(self):
        base = super().source_event()
        return base.model_copy(update={"event_level_overrides": {
            **base.event_level_overrides,
            REVIEWED_QUALIFICATION_WC_OVERRIDE: len(self.initial_qualification_wild_cards.nominees),
        }})


class TemplateSeedPortfolioEdition(ReviewedQualificationWildCardPortfolioEdition):
    """Reviewed explicit seed layers, with or without reserved Q slots."""

    schema_version: Literal["native_entry_portfolio_edition.v9"]
    qualification_seed_rule: QualificationSeedRule
    reviewed_initial_qualification_wild_cards: (
        ReviewedInitialQualificationWildCards | ReviewedInitialWildCardFieldPositions | None
    ) = Field(default=None, exclude_if=lambda value: value is None)

    @model_validator(mode="after")
    def check_reviewed_qualification_wild_cards(self):
        q = self.initial_qualification_wild_cards
        if q is not None:
            super().check_reviewed_qualification_wild_cards()
        elif isinstance(self.initial_main_wild_cards, ReviewedInitialWildCardFieldPositions):
            raise ValueError("Main-only WC requires identity review")
        if self.forecast_policy is not None:
            raise ValueError("Template seeding requires a reviewed non-forecast field")
        if self.qualification_seed_rule.main_binding is not None:
            if self.geometry.main_seed_count is not None:
                raise ValueError("MAIN_SEED_DUPLICATE_SOURCE")
            self.qualification_seed_rule.main_count(
                self.shape.standard_main_seeds, entrants=self.shape.main_entrants, wild_cards=self.wild_card_slots,
            )
        self.qualification_seed_rule.check_geometry(
            event_id=self.edition_id, sections=self.shape.qualifier_spots,
            players=self.shape.qualification_entrants, wild_cards=len(q.nominees) if q else 0,
        )
        return self

    def source_event(self):
        if self.initial_qualification_wild_cards is None:
            base = ReviewedMainWildCardPortfolioEdition.source_event(self)
        else:
            base = super().source_event()
        return base.model_copy(update={"event_level_overrides": {
            **base.event_level_overrides, SEED_RULE_KEY: self.qualification_seed_rule.model_dump_json(),
        }})


class SeededPhasePortfolioEdition(PhasePortfolioEdition, TemplateSeedPortfolioEdition):
    """Reuse the reviewed Q layer rule for independently dated, direct-entry fields."""

    schema_version: Literal["native_entry_portfolio_edition.v13"]

    @model_validator(mode="after")
    def require_direct_phase_field(self):
        if self.initial_main_wild_cards is not None or self.initial_qualification_wild_cards is not None:
            raise ValueError("PHASE_RANKING_DIRECT_ONLY")
        return self


class ReservedPhasePortfolioEdition(PhasePortfolioEdition, TemplateSeedPortfolioEdition):
    """Allocate nominated places on the frozen admission field before ranking the seeds."""

    schema_version: Literal["native_entry_portfolio_edition.v14"]
    reviewed_places: ClassVar[bool] = True

    @model_validator(mode="after")
    def require_reviewed_places(self):
        if self.initial_main_wild_cards is None and self.initial_qualification_wild_cards is None:
            raise ValueError("PHASE_RANKING_NOMINATIONS_REQUIRED")
        if self.availability_policy != CONCRETE_AVAILABILITY:
            raise ValueError("PHASE_RANKING_CONCRETE_AVAILABILITY_REQUIRED")
        return self


class SeededOpeningPortfolioEdition(OpeningPortfolioEdition, TemplateSeedPortfolioEdition):
    """Use the existing seed and nomination authorities before sealing the notice."""

    schema_version: Literal["native_entry_portfolio_edition.v11"]

    @model_validator(mode="after")
    def check_opening_reservations(self):
        if (self.wild_card_slots or self.initial_qualification_wild_cards) and (
            self.availability_policy != CONCRETE_AVAILABILITY
        ):
            raise ValueError("Opening Wild Cards require the concrete availability policy")
        return self

    def _opening_event(self):
        return SeededOpeningEvent.from_rule(self.opening_notice, self.qualification_seed_rule, self.wild_card_slots)


FAX_V03_WORLD_TOUR_CATEGORIES = Literal[
    "BRONZE",
    "SILVER",
    "GOLD",
    "PLATINUM",
    "EMERALD",
    "DIAMOND",
    "WORLD_CHAMPIONSHIP",
]


class ReviewedFaxV03PortfolioEdition(ReviewedQualificationWildCardPortfolioEdition):
    """Reviewed FAX v0.3 ordinary Edition with canonical ID and World Tour category."""

    schema_version: Literal["native_entry_portfolio_edition.v8"]
    edition_id: str = Field(pattern=r"^FAX-V03-[A-Z0-9]{2,16}$")
    category: FAX_V03_WORLD_TOUR_CATEGORIES
    result_validity_weeks: None = Field(default=None, exclude_if=lambda v: v is None)

    def source_event(self):
        base = super().source_event()
        return base.model_copy(update={"category": self.category})


@dataclass(frozen=True, slots=True)
class EntryPortfolio(native_qmain.NativeQMainPair):
    """Reuse the existing composed-source lifecycle, not its manual adoption."""

    finals: NativeFinalsReservation | None = None
    finals_reservations: tuple[NativeFinalsReservation, ...] = ()

    def __post_init__(self):
        if (not self.editions
                or any(not isinstance(edition, PortfolioEdition) for edition in self.editions)
                or len({edition.week.calendar for edition in self.editions}) != 1
            or len({edition.availability_policy for edition in self.editions}) != 1
                or tuple(e.edition_id for e in self.editions) != tuple(sorted({e.edition_id for e in self.editions}))):
            raise ValueError("Native Entry Portfolio needs nonempty, distinct owned Editions on one Run calendar")
        notices = [e.opening_notice.record_id for e in self.editions if isinstance(e, OpeningPortfolioEdition)]
        publications = {}
        for spec in archived_specs(self):
            prior = spec.opening_notice.prior
            if prior and publications.setdefault(prior.effective.ordinal, prior) != prior:
                raise ValueError("OPENING_CONFLICTING_HISTORICAL_PUBLICATIONS")
        if notices and (self.all_finals or len(set(notices)) != len(notices)):
            raise ValueError("Opening notices require unique records and ordinary Editions")
        orders = {getattr(e, "portfolio_order_policy", None) for e in self.editions}
        if len(orders) != 1:
            raise ValueError("A Portfolio cannot mix ordinary archive orders")
        if CHRONOLOGICAL_ORDER in orders and (
            self.all_finals or any(isinstance(e, ReviewedFaxV03PortfolioEdition) for e in self.editions)
        ):
            raise ValueError("The ordinary archive option cannot override a Finals or FAX order")
        by_id = {edition.edition_id: edition for edition in self.editions}
        for target in self.editions:
            for move in target.reviewed_transfers:
                source = by_id.get(move.from_edition_id)
                if source is None or reviewed_transfer(source, target, _slots) != move:
                    raise ValueError("Reviewed transfer does not match the owned venues and full schedule interval")
        if any(edition.forecast_policy != self.editions[0].forecast_policy for edition in self.editions):
            raise ValueError("All owned Editions must use the exact same frozen forecast policy")
        if self.finals_reservations:
            specs = self.finals_reservations
            if any(spec.cutoff_week.week > 61 or spec.cutoff_week.season_index >= 50
                   or spec.participant_capacity > 128 for spec in specs):
                raise ValueError("Multiple Finals exceed the shared v1 Race schema bounds")
            if (self.finals is not None or len(specs) < 2
                    or any(spec.portfolio_order_policy != CHRONOLOGICAL_ORDER for spec in specs)
                    or tuple(sorted(specs, key=lambda spec: (spec.week.ordinal, spec.edition_id))) != specs
                    or len({spec.edition_id for spec in specs}) != len(specs)
                    or len({spec.week.season_index for spec in specs}) != len(specs)):
                raise ValueError("Multiple Finals require distinct seasons and Edition identities in chronological order")
        for spec in self.all_finals:
            spec.validate_portfolio(self.editions)

    @property
    def all_finals(self):
        return (self.finals,) if self.finals is not None else self.finals_reservations

    def finals_for(self, edition_id):
        return next((spec for spec in self.all_finals if spec.edition_id == edition_id), None)

    def finals_at_cutoff(self, week):
        return next((spec for spec in self.all_finals if spec.cutoff_week == week), None)

    @property
    def schedule_week(self):
        earliest = min(e.announcement_week.ordinal for e in self.editions)
        earliest = min((earliest, *(spec.announcement_week.ordinal for spec in self.all_finals)))
        return 0 if earliest < 0 else earliest - 1

    @property
    def chronological_closure(self):
        if not self.all_finals:
            return getattr(self.editions[0], "portfolio_order_policy", None) == CHRONOLOGICAL_ORDER
        return all(
            spec.portfolio_order_policy == CHRONOLOGICAL_ORDER for spec in self.all_finals)

    def schedule_sources(self):
        """Freeze one prefix-closable order, without changing legacy schedules."""
        if self.chronological_closure:
            return tuple(sorted((*self.editions, *self.all_finals),
                                key=lambda source: (source.week.ordinal, source.edition_id)))
        ordinary = (
            tuple(sorted(self.editions, key=lambda source: (source.week.ordinal, source.edition_id)))
            if all(isinstance(source, ReviewedFaxV03PortfolioEdition) for source in self.editions)
            else self.editions
        )
        return (*ordinary, self.finals) if self.finals is not None else ordinary

    @property
    def cross_week(self):
        return any(edition.cross_week for edition in self.editions)

    def owns_shared_slot(self, slot):
        """Authenticate every participating authority against its owned schedule."""
        sources = {source.edition_id: source for source in self.editions}
        if not slot.authorities:
            return False
        for authority in slot.authorities:
            if (final := self.finals_for(authority.edition.edition_id)) is not None:
                evidence = authority.finals_draw_evidence
                if (evidence is None or authority.draw is None or authority.draw_seed != final.topology_seed
                        or authority.edition != final.planned_edition(run_id=slot.run_id, branch_id=slot.branch_id,
                                                                      command_id=authority.created_command_id)
                        or slot.week != final.week or slot.number not in (*final.slot_schedule.group_slots, *final.slot_schedule.knockout_slots)):
                    return False
                continue
            source = sources.get(authority.edition.edition_id)
            binding = authority.canonical_binding
            if (source is None or binding is None
                    or binding.schema_version != source.binding_schema
                    or binding.calendar_projection_fingerprint != source.fingerprint
                    or binding.schedule != source.schedule()
                    or (slot.week.ordinal, slot.number) not in _slots(source.schedule(), source.week.ordinal)):
                return False
        return True

    @property
    def forecast_policy(self):
        return self.editions[0].forecast_policy


    @property
    def population(self):
        ordinary = max(edition.shape.population for edition in self.editions)
        return max((ordinary, *(spec.participant_capacity for spec in self.all_finals)))

    @property
    def fingerprint(self):
        ordinary = [edition.fingerprint for edition in self.editions]
        if self.finals_reservations:
            return canonical_hash({"schema_version": "native_entry_portfolio_with_finals.v2",
                                   "ordinary": ordinary,
                                   "finals_reservations": [spec.fingerprint for spec in self.all_finals]})
        if self.finals is None:
            return canonical_hash(ordinary)
        return canonical_hash({"schema_version": "native_entry_portfolio_with_finals.v1",
                               "ordinary": ordinary, "finals": self.finals.fingerprint})


class PortfolioCommand(FrozenInput):
    schema_version: Literal[
        "native_entry_portfolio_slot.v1", "native_entry_portfolio_slot.v2",
    ] = SCHEMA
    stage: Literal["schedule", "decide", "draw", "adopt-draw", "finals-admission", "finals-draw"]
    ordinal: StrictInt = Field(ge=1)
    edition_id: str | None = None

    @model_validator(mode="after")
    def check_schema(self):
        if self.schema_version == FORECAST_SCHEMA and self.stage != "decide":
            raise ValueError("Forecast is allowed only for a frozen Entry Decision Slot")
        return self


def is_portfolio(command):
    return command.action == "resolve-live-entry" and command.data.get("schema_version") in COMMAND_SCHEMAS


def key(week, stage, ordinal=1, edition_id=None):
    if stage in ("draw", "adopt-draw"):
        return f"native-portfolio:draw:{edition_id}"
    return f"native-portfolio:{stage}:{week}:{ordinal}"


def receipt(rt, command_id):
    return next((row for row in rt.signed.receipts if row.command_id == command_id), None) or rt.history_receipt(command_id)


def has_receipt(rt, command_id):
    """Whether the Tour holds this command."""
    return any(row.command_id == command_id for row in rt.signed.receipts) or rt.has_history_receipt(command_id)


def _opening_notices(pilot, owner):
    return [spec.bound_notice(owner).model_dump(mode="json") for spec in pilot.editions
            if isinstance(spec, OpeningPortfolioEdition)]


def _root_main(rt, pilot):
    specs = archived_specs(pilot)
    if not specs:
        return None
    archived = reconstruct_main(rt.world, specs)
    root = rt.summary["facts"]["native_creation"]
    if (rt.world.run_id != rt.run_id or rt.world.branch_id != rt.branch_id
            or root.get("archived_main_fingerprint") != archived.fingerprint):
        raise G2IntegrityError("Archived Main differs from its original native root")
    return archived


def _closed_at_root(spec):
    return has_archived_main(spec) and spec.opening_notice.commitment is not None


def _final_evidence(spec, field, evidence):
    # The Draw owner resolves WC eligibility later. Only direct Q places
    # are assigned at commitment, before any substitutions.
    q_wc = spec.initial_qualification_wild_cards
    selected = field.qualification_player_ids
    if q_wc is not None:
        pending = len(q_wc.nominees)
        selected = selected[:spec.shape.qualification_entrants - pending]
        evidence = {**evidence, "qualification_wc_allocation_pending": pending}
    return {**evidence, "selected_qualification": list(selected)}


def _archived_cuts(rt, specs, archived, *, final=False):
    """Recover the exact field at a dated cut from the sealed applications."""
    origins = archived.origins()
    confirmed = {a.application_id for a in archived.applications() if a.status == "confirmed"} if final else set()
    stage = "final_commitment" if final else "main_close"
    cuts = {}
    for spec in specs:
        ranking = spec.bound_notice(rt)
        close = spec.dates()[stage]
        rows = tuple(row for group in origins.values() for row in group.values()
                     if row.event_id == spec.edition_id
                     and (row.application_id in confirmed if final else row.entry_window == "main"))
        field = resolve_calendar_entry_field(
            _entry_schedule(spec), ranking=ranking, submissions=rows, capacity=native_qmain.entry_capacity(spec),
            as_of=close, stage=stage, decision_slot=spec.decision_slots_per_week,
            archived_main=(ranking, origins),
        )
        cuts[spec.edition_id] = {
            "selected_main": list(field.direct_main_player_ids),
            "ranking": ranking.ranking_snapshot_fingerprint,
            "position": [close.ordinal, spec.decision_slots_per_week],
        }
        if final:
            evidence = {**cuts[spec.edition_id], "field_fingerprint": field.fingerprint}
            cuts[spec.edition_id] = _final_evidence(spec, field, evidence)
    return cuts


def draw_source_command(spec, command_id):
    return f"prestart-draw:{spec.edition_id}" if isinstance(spec.draw_week, PrestartWeek) else command_id


def _opening_draw_source(life, spec, origins, confirmed, package_fingerprint):
    ranking = spec.bound_notice(life)
    rows = tuple(row for group in origins.values() for row in group.values()
                 if row.event_id == spec.edition_id and row.application_id in confirmed)
    field = resolve_calendar_entry_field(
        _entry_schedule(spec), ranking=ranking, submissions=rows, capacity=native_qmain.entry_capacity(spec),
        as_of=spec.draw_week, stage="draw", archived_main=(ranking, origins),
    )
    if not _complete(spec, field):
        raise ValueError("OPENING_DRAW_INCOMPLETE")
    source_id = draw_source_command(spec, None)
    players = {r.player_id for r in rows}
    wc, q_wc = _allocate_wc(spec, field, source_id, players, players)
    inputs = native_qmain.build_draw_inputs(spec, source_id, ranking, field, wc, q_wc)
    return native_qmain.make_draw_source(spec, source_id, inputs, package_fingerprint)


def _opening_pair_warnings(spec, participants, reviewed):
    # Reject incompatible travel before creation. Only a global slot can
    # establish an actual collision between two players at the same site.
    for other, theirs in reviewed:
        warning = _check_pair(spec, participants, other, theirs)
        if warning:
            yield warning


def prepare_opening_draw_facts(life, specs, archive, package_fingerprint):
    """Seal synthetic Draws at creation, using only dated and confirmed professionals."""
    prior = [s for s in specs if isinstance(s.draw_week, PrestartWeek)]
    if not prior:
        return {}
    origins = archive.origins()
    confirmed = {a.application_id for a in archive.applications() if a.status == "confirmed"}
    draws = {}
    reviewed = []
    warnings = []
    for spec in prior:
        source = _opening_draw_source(life, spec, origins, confirmed, package_fingerprint)
        if len(prior) > 1:
            participants = native_qmain._draw_participants(source)
            warnings.extend(_opening_pair_warnings(spec, participants, reviewed))
            reviewed.append((spec, participants))
        draws[spec.edition_id] = source.model_dump(mode="json")
    # Retain the same pair review the user will see at adoption. A shared
    # position is advisory. Only the global slot knows the actual players.
    facts = {"prestart_draws": draws}
    if warnings:
        facts["prestart_commitment_review"] = sorted(warnings, key=lambda row: row["editions"])
    return facts


def _original_draw(rt, spec):
    if not isinstance(spec.draw_week, PrestartWeek):
        return None
    try:
        raw = rt.summary["facts"]["native_creation"]["prestart_draws"][spec.edition_id]
        source = native_qmain.FaxReferencePlayerDraw.model_validate_json(u_text(raw))
    except (KeyError, TypeError, ValueError) as exc:
        raise G2IntegrityError("Missing or invalid original Draw") from exc
    command = draw_source_command(spec, None)
    if (source.schema_version != spec.source_schema or source.source_event != spec.source_event()
            or source.draw.generated_by_command_id != command or source.draw_input.committed_by_command_id != command
            or source.calendar_projection_fingerprint != spec.fingerprint
            or source.run_package_state_fingerprint != rt.cp.competition_root.package_fingerprint
            or (source.draw_input.run_id, source.draw_input.branch_id) != (rt.run_id, rt.branch_id)):
        raise G2IntegrityError("Original Draw belongs to another source")
    return source


def _schedule_facts(rt, pilot):
    facts = {"opening_notices": _opening_notices(pilot, rt)}
    if archived := _root_main(rt, pilot):
        facts["archived_main_fingerprint"] = archived.fingerprint
        closed = [s for s in archived_specs(pilot)
                  if s.opening_notice.prior is not None
                  and (s.availability_policy == CONCRETE_AVAILABILITY or _closed_at_root(s))]
        if closed:
            facts["main_cutoff"] = _archived_cuts(rt, closed, archived)
        committed = [s for s in closed if _closed_at_root(s)]
        if committed:
            facts["final_commitment_fields"] = _archived_cuts(rt, committed, archived, final=True)
            draws = {s.edition_id: _original_draw(rt, s).fingerprint for s in committed
                     if isinstance(s.draw_week, PrestartWeek)}
            if draws:
                facts["prestart_draws"] = draws
    return facts


def verify_opening_notices(rt, pilot, portfolio_fingerprint):
    """Match the signed W1 schedule to the public facts already in the root."""
    facts = _schedule_facts(rt, pilot)
    notices = facts["opening_notices"]
    if not notices:
        return frozenset()
    ids = frozenset(row["announcement"]["event_id"] for row in notices)
    signed = receipt(rt, key(0, "schedule"))
    if signed is None and rt.signed.week.ordinal == 0:
        return ids  # Public on the root before the first Schedule command.
    info = _entry_from_receipt(signed, pilot, portfolio_fingerprint=portfolio_fingerprint)
    command = signed.request.get("command", {})
    if (command.get("command_id") != key(0, "schedule") or command.get("action") != "resolve-live-entry"
            or command.get("edition_id") is not None or not command.get("expected_saved_head")
            or command.get("data") != PortfolioCommand(stage="schedule", ordinal=1).model_dump(mode="json")
            or not signed.request.get("explicit_confirmation")
            or info != {"portfolio": portfolio_fingerprint, "stage": "schedule", "week": 0,
                        "ordinal": 1, **facts}):
        raise G2IntegrityError("Opening notice differs from the signed Portfolio schedule")
    return ids


def _entry_notices(rt, pilot, state, specs, fingerprint):
    historical = verify_opening_notices(rt, pilot, fingerprint)
    if historical and receipt(rt, key(0, "schedule")) is None:
        return False
    return all(spec.edition_id in historical or _announced(state, spec) for spec in specs)


def _entry_schedule(spec):
    return NativeEntrySchedule(
        edition_id=spec.edition_id, source_fingerprint=spec.fingerprint,
        timing=spec.entry_timing, first_play=spec.first_play,
        decision_slots_per_week=spec.decision_slots_per_week,
        eligibility_at=spec.week if spec.cross_week else None,
    )


def _windows(pilot, week):
    return tuple((e, window) for e in pilot.editions
                 if (window := entry_window_at(e.dates(), week)) in ("main", "qualification"))


def pending(rt):
    pilot = rt.native_qmain
    if not isinstance(pilot, EntryPortfolio):
        return None
    week = rt.state.week
    schedule_week = pilot.schedule_week
    candidates = []
    if week.ordinal == schedule_week:
        candidates.append(PortfolioCommand(stage="schedule", ordinal=1))
    if week.ordinal == 0:
        candidates.extend(PortfolioCommand(stage="adopt-draw", ordinal=1, edition_id=e.edition_id)
                          for e in pilot.editions if isinstance(e.draw_week, PrestartWeek))
    openings = _windows(pilot, week)
    if openings:
        candidates.extend(PortfolioCommand(stage="decide", ordinal=slot,
                                           schema_version=FORECAST_SCHEMA if pilot.forecast_policy else SCHEMA) for slot in
                          range(1, max(e.decision_slots_per_week for e, _ in openings) + 1))
    draw_editions = [e for e in pilot.editions if e.draw_week == week]
    if draw_editions and all(isinstance(e, ReviewedFaxV03PortfolioEdition) for e in draw_editions):
        draw_editions.sort(key=lambda e: (-e.point_table["champion"], e.edition_id))
    candidates.extend(PortfolioCommand(stage="draw", ordinal=1, edition_id=e.edition_id)
                      for e in draw_editions)
    if pilot.finals_at_cutoff(week) is not None:
        candidates.append(PortfolioCommand(stage="finals-admission", ordinal=1))
        candidates.append(PortfolioCommand(stage="finals-draw", ordinal=1))
    for command in candidates:
        command_id = key(week.ordinal, command.stage, command.ordinal, command.edition_id)
        if not receipt(rt, command_id):
            return {"edition_id": command.edition_id or "entry-portfolio", "stage": command.stage,
                    "command_id": command_id, "data": command.model_dump(mode="json")}
    return None


def _entry_from_receipt(signed, pilot, *, portfolio_fingerprint=None):
    """Use one authenticated row, with the same fail-closed portfolio binding."""
    result = signed.result.get("entry") if signed else None
    if not isinstance(result, dict) or result.get("portfolio") != (
        pilot.fingerprint if portfolio_fingerprint is None else portfolio_fingerprint
    ):
        raise G2IntegrityError("Automatic Entry Portfolio lacks exact Saved history")
    return result


def _entry(rt, pilot, command_id, *, portfolio_fingerprint=None):
    return _entry_from_receipt(receipt(rt, command_id), pilot, portfolio_fingerprint=portfolio_fingerprint)


def _previous_command(pilot, position):
    """Select the chronologically applicable command, not receipt-reported metadata."""
    current, slot = position
    previous = []
    for spec in pilot.editions:
        dates = spec.dates()
        ordinal = min(current, dates["qualification_close"].ordinal)
        count = spec.decision_slots_per_week
        if ordinal == current:
            count = min(count, slot - 1)
            if count == 0:
                ordinal -= 1
                count = spec.decision_slots_per_week
        if ordinal >= max(0, dates["main_open"].ordinal):
            previous.append((ordinal, count))
    if previous:
        ordinal, count = max(previous)
        return key(ordinal, "decide", count)
    return None


def _previous(rt, pilot, position, *, portfolio_fingerprint=None):
    """Read one exact earlier slot; it retains all then-current applications."""
    command = _previous_command(pilot, position)
    return (_entry(rt, pilot, command, portfolio_fingerprint=portfolio_fingerprint)
            if command is not None else None)


def _carried(rt, entry):
    """``(applications, occupied priorities)`` that one decision hands to the next."""
    result = entry_evidence.read_result(rt, entry)
    return result.applications, getattr(result, "occupied_priorities", ())


def _closed_editions(pilot, week_ordinal):
    """Editions whose final Entry list no decision of this week or later reads.

    A Draw of this same week still reads the list from the preceding decision.
    Concrete availability also warns about collisions with drawn Editions that
    are not played yet, so those stay live until their own week.
    """
    return frozenset(
        spec.edition_id for spec in pilot.editions
        if max(0, spec.draw_week.ordinal) < week_ordinal
        and (spec.availability_policy != CONCRETE_AVAILABILITY or spec.week.ordinal <= week_ordinal))


def _previous_carry(rt, pilot, position, *, portfolio_fingerprint):
    """What the exact earlier slot of ``_previous`` carries; see ``_carried``."""
    command = _previous_command(pilot, position)
    if command is None:
        if (position == (0, 1) or any(_closed_at_root(s) for s in pilot.editions)) and (
                archived := _root_main(rt, pilot)):
            return archived.applications(), ()
        return (), ()

    build = partial(_carried, rt)

    memo = entry_evidence.active(rt)
    if memo is None:
        return build(_entry(rt, pilot, command, portfolio_fingerprint=portfolio_fingerprint))
    return memo.fact(rt, command, "applications", portfolio_fingerprint,
                     partial(_entry_from_receipt, pilot=pilot, portfolio_fingerprint=portfolio_fingerprint), build)


def _origin_evidence(memo, rt, pilot, position, portfolio_fingerprint):
    """``(ranking pairs, original submissions)`` of one signed decision slot."""
    def build(entry):
        rows = origin_submissions(position, NativeEntryResolution.model_validate_json(
            canonical_bytes(entry["resolution"])))
        return tuple(sorted(entry["rankings"].items())), tuple(rows.values())

    return memo.fact(rt, key(position[0], "decide", position[1]), "origin", portfolio_fingerprint,
                     partial(_entry_from_receipt, pilot=pilot, portfolio_fingerprint=portfolio_fingerprint), build)


@dataclass(frozen=True)
class SavedEntryInspection:
    """One exact probe's private authenticated Entry inputs and public result."""

    public: dict
    portfolio_fingerprint: str
    command: str | None
    result: dict | None
    parsed: EntryPortfolioResult | None
    opening_ids: frozenset[str] = frozenset()


def past_editions(pilot, week_ordinal):
    """Editions whose own week is over. Their Entry lists and Draws can no longer change."""
    return tuple(spec for spec in pilot.editions if spec.week.ordinal < week_ordinal)


def _saved_entries(rt, pilot, commands, fingerprint):
    """``(command, entry)`` of each Saved command; like ``_entry``, but in one archive traversal."""
    missing = dict.fromkeys(commands)
    # A Working Draft may already have archived a row of the Saved window. The Saved window goes first.
    for signed in rt.signed.receipts:
        if signed.command_id in missing:
            del missing[signed.command_id]
            yield signed.command_id, _entry_from_receipt(signed, pilot, portfolio_fingerprint=fingerprint)
    with history_lookup.ancestor_receipts(rt):
        for signed in rt.iter_history_receipts(list(missing)):
            yield signed.command_id, _entry_from_receipt(signed, pilot, portfolio_fingerprint=fingerprint)


def _draw_outcomes(rt, pilot, specs, fingerprint):
    """Edition ID -> outcome of its Saved Draw."""
    commands = {key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id): spec.edition_id for spec in specs}
    return {commands[command]: entry.get("outcome")
            for command, entry in _saved_entries(rt, pilot, commands, fingerprint)}


def inspect_saved_entries(rt, *, include_applications, editions=None):
    """Verify the Draw of every shown Edition even when only publication labels are requested.

    ``editions`` limits the result to a subset of the owned Editions.
    """
    pilot = rt.native_qmain
    if not isinstance(pilot, EntryPortfolio):
        return None
    week = rt.signed.week
    openings = _windows(pilot, week)
    maximum = max((spec.decision_slots_per_week for spec, _ in openings), default=0)
    # A same-week future decision must not look like missing persisted history.
    pending = next((slot for slot in range(1, maximum + 1)
                    if not receipt(rt, key(week.ordinal, "decide", slot))), maximum + 1)
    # The inspection uses one immutable package projection; do not re-hash it
    # per receipt or retain a cache across Saved heads.
    fingerprint = pilot.fingerprint
    historical = verify_opening_notices(rt, pilot, fingerprint)
    command = _previous_command(pilot, (week.ordinal, pending))
    last = _entry(rt, pilot, command, portfolio_fingerprint=fingerprint) if command is not None else None
    parsed = entry_evidence.read_result(rt, last) if last else None
    shown = pilot.editions if editions is None else editions
    lists = (_applications_by_edition(rt, pilot, command, last, parsed, fingerprint, shown)
             if include_applications and parsed else {})
    if include_applications and last is None and (archived := _root_main(rt, pilot)):
        wanted = {spec.edition_id for spec in shown}
        for app in archived.applications():
            if app.edition_id in wanted:
                lists.setdefault(app.edition_id, []).append(app)
    outcomes = _draw_outcomes(rt, pilot, shown, fingerprint)
    rows = []
    for spec in shown:
        if spec.edition_id not in outcomes and spec.edition_id not in historical and not _announced(rt.signed, spec):
            continue
        rows.append({
            "edition_id": spec.edition_id,
            "applications": [{"player_id": app.player_id, "origin": app.origin, "status": app.status}
                             for app in lists.get(spec.edition_id, ()) if app.status != "withdrawn"],
            "draw_outcome": outcomes.get(spec.edition_id),
        })
    return SavedEntryInspection(
        public={"edition_lists": rows, "saved_slot": [last["week"], last["ordinal"]] if last else None},
        portfolio_fingerprint=fingerprint, command=command, result=last, parsed=parsed, opening_ids=historical,
    )


def is_public(rt, spec, *, opening_ids=None):
    """Include reviewed pre-Run announcements from this Saved inspection."""
    if isinstance(spec, OpeningPortfolioEdition):
        if opening_ids is None:
            pilot = rt.native_qmain
            opening_ids = verify_opening_notices(rt, pilot, pilot.fingerprint)
        if spec.edition_id in opening_ids:
            return True
    return has_receipt(rt, key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)) or _announced(rt.signed, spec)


def _applications_by_edition(rt, pilot, last_command, last, parsed, fingerprint, shown):
    """The list of each shown Edition; one closed in the v2 result comes from its own decision."""
    wanted = {spec.edition_id for spec in shown}
    lists = {}
    for app in parsed.applications:
        if app.edition_id in wanted:
            lists.setdefault(app.edition_id, []).append(app)
    if entry_evidence.result_format(rt) is None:
        return lists
    consumed, dropped = _closed_list_commands(pilot, last["week"])
    root_lists = {s.edition_id for s in shown if _closed_at_root(s) and s.edition_id not in lists}
    if root_lists:
        for app in _root_main(rt, pilot).applications():
            if app.edition_id in root_lists:
                lists.setdefault(app.edition_id, []).append(app)
    for week, command in sorted(at for at in {*consumed, *dropped}
                                if wanted & (consumed.get(at, set()) | dropped.get(at, set()))):
        entry = last if command == last_command else _entry(
            rt, pilot, command, portfolio_fingerprint=fingerprint)
        # Lists dropped here were read from an earlier decision, so check them first.
        _check_closed_lists(entry, dropped.get((week, command), set()),
                            {name: lists.get(name, ()) for name in wanted})
        if editions := wanted & consumed.get((week, command), set()):
            for app in _carried(rt, entry)[0]:
                if app.edition_id in editions:
                    lists.setdefault(app.edition_id, []).append(app)
    return lists


def _closed_list_commands(pilot, week_ordinal):
    """``(consumed, dropped)``: ``(week, decision command)`` -> Editions closed by this week.

    ``consumed`` names the decision that the Edition's Draw read. ``dropped``
    names the first later decision without that list, which records its count
    and fingerprint. Both follow from the reviewed schedule, never from receipts.
    """
    slots = {}
    for spec in pilot.editions:
        dates = spec.dates()
        for week in range(max(0, dates["main_open"].ordinal), dates["qualification_close"].ordinal + 1):
            slots[week] = max(slots.get(week, 0), spec.decision_slots_per_week)
    weeks = sorted(slots)
    consumed, dropped = {}, {}
    gone = _closed_editions(pilot, week_ordinal)
    for spec in pilot.editions:
        if spec.edition_id not in gone:
            continue
        before = bisect_left(weeks, spec.draw_week.ordinal) - 1
        if before < 0:
            if not _closed_at_root(spec):
                raise G2IntegrityError("A drawn Edition has no earlier Entry decision")
        else:
            week = weeks[before]
            consumed.setdefault((week, key(week, "decide", slots[week])), set()).add(spec.edition_id)
        first = max(0, spec.draw_week.ordinal) + 1
        if spec.availability_policy == CONCRETE_AVAILABILITY:
            first = max(first, spec.week.ordinal)
        week = weeks[bisect_left(weeks, first)]
        dropped.setdefault((week, key(week, "decide", 1)), set()).add(spec.edition_id)
    return consumed, dropped


def _check_closed_lists(entry, dropped, lists):
    """The closing decision must name exactly the lists that its predecessors hold.

    It may close more Editions than the rebuilt ``lists``. Their names must still
    follow from the schedule; their content is checked when they are read.
    """
    recorded = [ClosedEntryList.model_validate(row) for row in entry["portfolio_result"]["closed"]]
    rebuilt = [ClosedEntryList(edition_id=name, applications=len(lists[name]),
                               fingerprint=entry_list_fingerprint(lists[name]))
               for name in sorted(dropped & lists.keys()) if lists[name]]
    names = [row.edition_id for row in recorded]
    if (names != sorted(set(names)) or not dropped.issuperset(names)
            or [row for row in recorded if row.edition_id in lists] != rebuilt):
        raise G2IntegrityError("Closed Entry lists differ from the decision that closed them")


def _public_admission(rt, pilot, spec, fingerprint):
    """The public part of one Saved admission.

    Every Finals of the career stays in the view. Its archived row is
    authenticated for each view, but decoded only once per open career.
    """
    command = key(spec.cutoff_week.ordinal, "finals-admission")
    signed = next((row for row in rt.signed.receipts if row.command_id == command), None)
    known = rt.public_admissions.get(command)
    if (signed is None and known is not None and known[0] == fingerprint
            and history_lookup.reread_receipt(rt, command, known[1])):
        return known[2]
    digest = None
    if signed is None:
        digest, signed = rt.history_receipt_row(command)
        if signed is None:
            return None
    frozen = _entry_from_receipt(signed, pilot, portfolio_fingerprint=fingerprint)["admission"]
    # Race standings are sporting public data; never expose private tie
    # tokens, full provenance, or unsaved candidates in the Admin view.
    public = {
        "edition_id": spec.edition_id,
        "cutoff_week": spec.cutoff_week.model_dump(mode="json"),
        "race": [{"rank": row["rank"], "player_id": row["player_id"], "race_points": row["race_points"]}
                 for row in frozen["race"]["rows"]],
        "participants": frozen["selection"]["participants"],
    }
    if passed_over := frozen.get("passed_over_player_ids"):
        public["passed_over"] = [{"player_id": player_id, "reason": "retired"} for player_id in passed_over]
    if digest is not None:
        rt.public_admissions[command] = fingerprint, digest, public
    return public


def saved_source(rt):
    """What the two Saved views below are read from: equal sources give equal views.

    Both read only the Saved week, its announcements, the reviewed package of
    the career and receipts named by ``key``, in the Saved window or the archive.
    """
    return (rt.signed.week, rt.signed.transitions, rt.closed["tour.receipts"].root,
            tuple(row for row in rt.signed.receipts if row.command_id.startswith("native-portfolio:")))


def public_inspection(rt):
    """Saved-only list, with no technical provenance, hidden score or private priorities.

    Editions of earlier weeks are only counted, so their lists do not slow down
    every read. ``entry_lists`` serves them complete, page by page.
    """
    pilot = rt.native_qmain
    if not isinstance(pilot, EntryPortfolio):
        return None
    past = {spec.edition_id for spec in past_editions(pilot, rt.signed.week.ordinal)}
    result = inspect_saved_entries(rt, include_applications=True, editions=tuple(
        spec for spec in pilot.editions if spec.edition_id not in past))
    public = {**result.public, **({"past_editions": len(past)} if past else {})}
    rows = []
    for spec in pilot.all_finals:
        if rt.signed.week.ordinal < spec.cutoff_week.ordinal:
            continue
        admission = _public_admission(rt, pilot, spec, result.portfolio_fingerprint)
        if admission is None:
            continue
        drawn = has_receipt(rt, key(spec.cutoff_week.ordinal, "finals-draw"))
        rows.append({**admission, "draw_status": "draw_saved" if drawn else "admission_saved"})
    if pilot.finals_reservations:
        return {**public, "finals_reservations": rows}
    return {**public, "finals": rows[0]} if rows else public


def admin_commitment_attention(rt):
    """Only current Saved week warnings. Full evidence remains on signed receipts."""
    pilot = rt.native_qmain
    if not isinstance(pilot, EntryPortfolio) or pilot.editions[0].availability_policy != CONCRETE_AVAILABILITY:
        return None
    week = rt.signed.week
    openings = _windows(pilot, week)
    rows = []
    fingerprint = None
    for slot in range(1, max((spec.decision_slots_per_week for spec, _ in openings), default=0) + 1):
        signed = receipt(rt, key(week.ordinal, "decide", slot))
        if signed is not None:
            if fingerprint is None:
                fingerprint = pilot.fingerprint
            rows.extend(_entry_from_receipt(signed, pilot, portfolio_fingerprint=fingerprint).get("cutoff_attention", ()))
    return rows


def _snapshot(rt, spec, *, verified_rankings=None):
    publication = spec.dates()["ranking_publication_week"]
    if isinstance(publication, PrestartWeek):
        return spec.bound_notice(rt).publication
    snapshot = (rt.ranking_at(publication.ordinal) if verified_rankings is None
                else verified_rankings.get(publication.ordinal))
    if snapshot is None or (snapshot.week.season_index, snapshot.week.week) != (publication.season_index, publication.week):
        raise ValueError("Portfolio Draw requires its exact Official ranking")
    return snapshot


def _preferences(rt, life, openings, ordinal):
    from beta_engine.core import DeterministicRng, SeedScope

    choices = []
    profiles = {p.player_id: p for p in rt.world.players}
    countries_cache = None
    projection_cache = {}
    date = life.week.calendar_position
    for spec, _ in openings:
        event = spec.source_event()
        if countries_cache is None:
            countries_cache = legacy._countries(rt, event)
        elif event.host_country not in countries_cache:
            countries_cache = legacy._countries(rt, event)
        countries = countries_cache
        engine = EntryEngine(DeterministicRng(spec.seed), spec.tuning)
        templates = entry_template_from_event_snapshot(event)
        rng = engine.rng.branch(SeedScope.WEEK, date.calendar_year, date.year_week, event.event_id, ordinal)
        perc_key = (spec.seed, spec.perception.model_dump_json())
        for identity, record in legacy._eligible(rt, life, event):
            if identity.player_id not in profiles:
                raise ValueError("Automatic Portfolio requires the owned saved player profile")
            pkey = (identity.player_id, perc_key)
            cached = projection_cache.get(pkey)
            if cached is None:
                cached = legacy._projection(
                    rt, identity, record, profiles[identity.player_id], spec.perception, spec.seed, life.week,
                )
                projection_cache[pkey] = cached
            player, observation = cached
            decision = engine.decide_entry(player=player, player_country=countries[player.nationality],
                                           event=event, template=templates, event_rng=rng)
            choices.append(EntryPreference(
                player_id=identity.player_id, edition_id=spec.edition_id,
                interested=decision.target != EntryTarget.NONE, score=decision.entry_score,
                evidence=canonical_hash([decision.model_dump(mode="json"), observation]),
            ))
    return tuple(sorted(choices, key=lambda row: row.key))


class PortfolioEntryService(CalendarTourService):
    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _entry_checkpoint_allowed(self, checkpoint, command):
        return isinstance(self.runtime.native_qmain, EntryPortfolio) and checkpoint.week == self.runtime.signed.week

    def _apply(self, _session, _ctx, state, authority, command, **_kwargs):
        rt = self.runtime
        pilot = rt.native_qmain
        due = pending(rt)
        if command.data.get("schema_version") == native_entry_lock.SCHEMA:
            if not isinstance(pilot, EntryPortfolio):
                raise ValueError("Manual Entry lock requires the exact owned Portfolio")
            return native_entry_lock.apply_admin(rt, pilot, state, authority, command, due, _previous, _windows)
        intent = PortfolioCommand.model_validate_json(u_text(command.data))
        if (not isinstance(pilot, EntryPortfolio) or command.edition_id is not None or authority is not None
                or not due or command.command_id != due["command_id"] or due["data"] != intent.model_dump(mode="json")
                or state != rt.signed or rt.pending):
            raise ValueError("Entry Portfolio needs the exact next clean Saved slot")
        result = {"command_id": command.command_id, "action": command.action, "manual_save_required": True}
        info = {"portfolio": pilot.fingerprint, "stage": intent.stage, "week": state.week.ordinal,
                "ordinal": intent.ordinal}
        if intent.stage == "schedule":
            planned = tuple(CalendarEditionAuthority(
                edition=(spec.planned_edition(run_id=state.run_id, branch_id=state.branch_id,
                                              command_id=command.command_id)
                         if isinstance(spec, NativeFinalsReservation) else _planned_edition(spec)),
                created_command_id=command.command_id, created_saved_head=rt.head_id,
            ) for spec in pilot.schedule_sources() if not isinstance(spec, OpeningPortfolioEdition))
            # Historical notices cannot be represented by an unbound planned
            # Edition. The normal canonical Draw will adopt each one exactly once.
            facts = _schedule_facts(rt, pilot)
            if facts["opening_notices"]:
                info.update(facts)
            if pilot.finals is not None:
                info["finals_reservation_fingerprint"] = pilot.finals.fingerprint
            elif pilot.finals_reservations:
                info["finals_reservation_fingerprints"] = {
                    spec.edition_id: spec.fingerprint for spec in pilot.all_finals}

            if pilot.chronological_closure:
                info["portfolio_order_policy"] = CHRONOLOGICAL_ORDER
                info["scheduled_edition_ids"] = [row.edition.edition_id for row in planned]
            return state.model_copy(update={"editions": (*state.editions, *planned)}), {**result, "entry": info}
        if intent.stage == "finals-admission":
            from beta_engine.experiment_gen2 import native_finals_admission

            rt._check_head()
            admission = native_finals_admission.build(
                rt, pilot, spec=pilot.finals_at_cutoff(state.week),
                command_id=command.command_id, source_saved_head=rt.head_id,
            )
            info["admission"] = admission.model_dump(mode="json")
            info["admission_fingerprint"] = admission.fingerprint
            return state, {**result, "entry": info}
        if intent.stage == "finals-draw":
            from beta_engine.experiment_gen2 import native_finals_draw

            spec = pilot.finals_at_cutoff(state.week)
            if spec is None or state.week != spec.cutoff_week or state.slot_cursor:
                raise ValueError("Finals Draw requires the clean exact Saved cutoff")
            admission_id = key(spec.cutoff_week.ordinal, "finals-admission")
            admission = native_finals_draw.read_admission(receipt(rt, admission_id), pilot, admission_id, spec=spec)
            planned = next((a for a in state.editions if a.edition.edition_id == spec.edition_id), None)
            if planned is None or planned.draw is not None:
                raise ValueError("Finals Draw requires the exact unplayed reservation")
            verify_planned_finals(rt, pilot, planned)
            verify_finals_publication(state, pilot, spec=spec)
            drawn = native_finals_draw.build(planned, spec, admission, admission_id=admission_id,
                                            command_id=command.command_id, source_saved_head=rt.head_id)
            participants = set(drawn.field.direct_main_player_ids)
            for other in state.editions:
                source = native_qmain.owned_edition(pilot, other.edition.edition_id)
                if source is not None and other.canonical_binding is not None and not other.result_confirmed:
                    _check_finals_overlap(spec, participants, source, native_qmain._draw_participants(other.canonical_binding))
            info.update(native_finals_draw.result_info(admission, drawn))
            return state.model_copy(update={"editions": tuple(drawn if a is planned else a for a in state.editions)}), {
                **result, "entry": info, "draw": drawn.draw.model_dump(mode="json"),
            }
        life, _ = rt._native_inputs()
        if (not life.policy.requires_turn_pro or life.week != state.week
                or (life.run_id, life.branch_id, life.fingerprint) != (state.run_id, state.branch_id, state.lifecycle_fingerprint)):
            raise G2IntegrityError("Portfolio lifecycle does not own this Saved week")
        # Preview and Execute each bind their own exact package. Reuse only
        # this application's fingerprint, never a proof from a prior command.
        fingerprint = info["portfolio"]
        if intent.stage == "decide":
            position = (life.week.ordinal, intent.ordinal)
            if intent.ordinal == 1:
                # No manual lock can precede the first slot of a week, so only
                # the retained applications of the earlier slot are needed.
                previous = None
                previous_apps, occupied = _previous_carry(rt, pilot, position, portfolio_fingerprint=fingerprint)
            else:
                previous = _previous(rt, pilot, position, portfolio_fingerprint=fingerprint)
                previous_apps, occupied = _carried(rt, previous) if previous else ((), ())
            closed_history = None
            if entry_evidence.result_format(rt) is not None:
                previous_apps, *closed_history = close_entry_lists(
                    previous_apps, occupied, _closed_editions(pilot, life.week.ordinal))
            active = tuple((edition, window) for edition, window in _windows(pilot, life.week)
                           if intent.ordinal <= edition.decision_slots_per_week)
            if not _entry_notices(rt, pilot, state, (spec for spec, _ in active), fingerprint):
                raise ValueError("Entry Portfolio requires actual Saved public announcements")
            choices = _preferences(rt, life, active, intent.ordinal)
            forecast = None
            if intent.schema_version == FORECAST_SCHEMA:
                from beta_engine.experiment_gen2.entry_forecast_context import (
                    forecast_choices,
                )

                choices, forecast = forecast_choices(rt, life, active, intent.ordinal, choices, pilot.forecast_policy)
            schedules = tuple(_entry_schedule(spec) for spec, _ in active)
            eligible = tuple(c.key for c in choices)
            prior, lock_proof = native_entry_lock.apply_to_slot(
                rt, pilot, position, previous, previous_apps, command.command_id, eligible,
            )
            frozen = freeze_calendar_entry_slot(
                life, schedules, slot=intent.ordinal, public_ids=(spec.edition_id for spec, _ in active),
                prior=prior, closed_history=closed_history,
            )
            policy_id = FORECAST_POLICY if intent.schema_version == FORECAST_SCHEMA else POLICY
            resolved = resolve_native_portfolio_slot(
                life, frozen, choices,
                context=(USE_FROZEN_FINGERPRINT if forecast is None else canonical_hash([frozen.fingerprint, forecast])),
                policy_id=policy_id,
            )
            changed, resolution = resolved.portfolio, resolved.resolution
            rankings = {spec.edition_id: _snapshot(rt, spec).fingerprint for spec, window in active
                        if life.week.ordinal >= spec.dates()["main_close"].ordinal}
            native_phase_rankings.record_cutoffs(rt, active, position, command.command_id, info)
            if pilot.editions[0].availability_policy == CONCRETE_AVAILABILITY:
                info.update(_review_cutoffs(rt, pilot, state, life, frozen.position, changed.applications,
                                            resolution, command.command_id))
            return state, {**result, "entry": {**info, "portfolio_result": changed.model_dump(mode="json"),
                                              "resolution": resolution.model_dump(mode="json"), "rankings": rankings,
                                              **({"forecast": forecast} if forecast is not None else {}),
                                              **({"manual_lock_fingerprint": lock_proof} if lock_proof else {})}}
        previous_apps, _ = _previous_carry(rt, pilot, (life.week.ordinal, 1), portfolio_fingerprint=fingerprint)
        spec = next(e for e in pilot.editions if e.edition_id == intent.edition_id)
        snapshot, ranking, field = _build_field(rt, pilot, spec, state, life, previous_apps, command.command_id,
                                                portfolio_fingerprint=fingerprint)
        others = tuple(row for row in state.editions if row.edition.edition_id != spec.edition_id)
        info = {**info, "edition_id": spec.edition_id, "ranking": snapshot.fingerprint}
        if not _complete(spec, field):
            return state.model_copy(update={"editions": others}), {
                **result, "entry": {**info, "outcome": "insufficient_applications"}}
        original = _original_draw(rt, spec)
        if original is not None:
            info["original_draw_fingerprint"] = original.fingerprint
        source_id = draw_source_command(spec, command.command_id)
        wild_cards, q_wc = _resolve_reviewed_wc(rt, life, spec, field, source_id)
        participants = _participants(field, wild_cards, q_wc)
        warnings = list(_require_available_draw(pilot, spec, participants, others))
        if not isinstance(spec, ReviewedFaxV03PortfolioEdition):
            for other in pilot.editions:
                if other.edition_id == spec.edition_id or other.draw_week != spec.draw_week:
                    continue
                if receipt(rt, key(other.draw_week.ordinal, "draw", edition_id=other.edition_id)):
                    continue
                other_id = key(other.draw_week.ordinal, "draw", edition_id=other.edition_id)
                _, _, other_field = _build_field(rt, pilot, other, state, life, previous_apps, other_id,
                                                  portfolio_fingerprint=fingerprint)
                if _complete(other, other_field):
                    other_wc, other_q_wc = _resolve_reviewed_wc(
                        rt, life, other, other_field, draw_source_command(other, other_id),
                    )
                    warning = _check_pair(spec, participants, other, _participants(other_field, other_wc, other_q_wc))
                    if warning:
                        warnings.append(warning)
        if spec.availability_policy == CONCRETE_AVAILABILITY:
            info["commitment_review"] = sorted(warnings, key=lambda row: row["editions"])
        adopted, detail = native_qmain.bind_draw(
            rt, spec, command, ranking, field, wild_card_authority=wild_cards,
            qualification_wild_card_authority=q_wc, original=original,
        )
        if wild_cards is not None:
            detail["initial_wild_card_authority"] = wild_cards.model_dump(mode="json")
            detail["initial_rwc_available_player_ids"] = remaining_reviewed_reserves(field, wild_cards)
        if q_wc is not None:
            detail["initial_qualification_wild_card_authority"] = q_wc.model_dump(mode="json")
        next_editions = (
            tuple(adopted if row.edition.edition_id == spec.edition_id else row for row in state.editions)
            if pilot.chronological_closure or isinstance(spec, ReviewedFaxV03PortfolioEdition)
            else (*others, adopted)
        )
        return state.model_copy(update={"editions": next_editions}), {
            **result, **detail, "entry": {**info, "outcome": "drawn"}}


def _receipt_position(rt):
    """Invalidate a local read on intervening writes. Never authenticate via counters."""
    rt.store.assert_same_file()
    db = rt.store.db
    return (db, db.total_changes, db.execute("PRAGMA data_version").fetchone(),
            rt.run_id, rt.pointer_id, rt.branch_id, rt.head_id, rt.head_root, rt.draft_version)


def _signed_commitment(rt, pilot, spec, fingerprint):
    schedule = _entry(rt, pilot, key(0, "schedule"), portfolio_fingerprint=fingerprint)
    final = schedule.get("final_commitment_fields", {}).get(spec.edition_id)
    if not final or final.get("position") != [spec.dates()["final_commitment"].ordinal, spec.decision_slots_per_week]:
        raise G2IntegrityError("Missing original Final Commitment for W1 Draw")
    return final



def _build_field(rt, pilot, spec, state, life, previous_apps, command_id, *, portfolio_fingerprint):
    if not _entry_notices(rt, pilot, state, (spec,), portfolio_fingerprint):
        raise ValueError("Portfolio Draw requires its actual Saved announcement")
    snapshot = _snapshot(rt, spec)
    main_close = spec.dates()["main_close"]
    # For archived Main the signed root and W1 Schedule own the cutoff.
    # Check its first live Q decision too. Never request a negative live receipt.
    position = (0, 1) if isinstance(main_close, PrestartWeek) else (main_close.ordinal, spec.decision_slots_per_week)
    before = _receipt_position(rt)
    memo = entry_evidence.active(rt)
    final = None
    if _closed_at_root(spec):
        final = _signed_commitment(rt, pilot, spec, portfolio_fingerprint)
        rankings = {spec.edition_id: final["ranking"]}
        main_close_proof = None
    elif memo is None:
        close = _entry(rt, pilot, key(position[0], "decide", position[1]),
                       portfolio_fingerprint=portfolio_fingerprint)
        rankings = close["rankings"]
        # Retain only the potential origin proof, not another full application list.
        main_close_proof = (position, close.get("resolution"))
        del close
    else:
        rankings = dict(_origin_evidence(memo, rt, pilot, position, portfolio_fingerprint)[0])
        main_close_proof = None
    if rankings.get(spec.edition_id) != snapshot.fingerprint:
        raise G2IntegrityError("Portfolio Draw changed the frozen Main close ranking")
    eligible = {identity.player_id for identity, _ in legacy._eligible(rt, life, spec.source_event())}
    if spec.initial_main_wild_cards is not None:
        # Exact reviewed Draw-time facts only: an explicitly unavailable
        # athlete cannot enter Q/Main by passing through ordinary admissions.
        eligible.difference_update(spec.initial_main_wild_cards.explicitly_unavailable)
    if isinstance(spec, ReviewedFaxV03PortfolioEdition):
        # Provisional FAX v0.3 commitment policy: higher-prestige overlapping
        # editions draw first; players already committed to an overlapping drawn
        # edition are excluded from lower-prestige overlapping draws.
        own_weeks = {w for w, _ in _slots(spec.schedule(), spec.week.ordinal)}
        for row in state.editions:
            if row.canonical_binding is None or row.edition.edition_id == spec.edition_id:
                continue
            other = native_qmain.owned_edition(pilot, row.edition.edition_id)
            if other is None:
                continue
            if {w for w, _ in _slots(other.schedule(), other.week.ordinal)} & own_weeks:
                eligible.difference_update(native_qmain._draw_participants(row.canonical_binding))
    apps = tuple(app for app in previous_apps if app.edition_id == spec.edition_id
                 and app.status == "confirmed" and app.player_id in eligible)
    archived = _root_main(rt, pilot) if has_archived_main(spec) else None
    origins = archived.origins() if archived else {}
    rows = _application_evidence(rt, pilot, apps, portfolio_fingerprint=portfolio_fingerprint,
                                 main_close=main_close_proof, memo=memo, archived_origins=origins)
    if before != _receipt_position(rt):
        raise G2ConflictError("Saved history changed during Draw field verification")
    if isinstance(spec, PhasePortfolioEdition):
        pubs = native_phase_rankings.for_draw(rt, pilot, spec, command_id, portfolio_fingerprint)
        field = native_phase_rankings.phase_field(
            spec, _entry_schedule(spec), rows, pubs.entry, as_of=life.week, stage="draw",
        )
        return snapshot, pubs, field
    ranking = _ranking_authority(spec, state, snapshot, command_id)
    field = resolve_calendar_entry_field(
        _entry_schedule(spec), ranking=ranking, submissions=rows,
        capacity=native_qmain.entry_capacity(spec), stage="draw",
        main_release=getattr(spec, "main_release", None), main_offer=getattr(spec, "main_offer", None),
        as_of=spec.draw_week if isinstance(spec.draw_week, PrestartWeek) else life.week,
        archived_main=(spec.bound_notice(rt), origins) if archived else None,
    )
    if final and field.fingerprint != final["field_fingerprint"]:
        raise G2IntegrityError("W1 Draw differs from archived Final Commitment")
    return snapshot, ranking, field


def _ranking_authority(spec, state, snapshot, command_id):
    if isinstance(spec.entry_timing, PrestartEntryTiming):
        bound = spec.bound_notice(state)
        if bound.publication != snapshot:
            raise G2IntegrityError("Historical ranking differs from its owned publication")
        return bound
    return TournamentRankingSnapshotAuthority(
        schema_version="tournament_ranking_snapshot_authority.v2",
        run_id=state.run_id, branch_id=state.branch_id, event_id=spec.edition_id,
        ranking_week=spec.dates()["ranking_publication_week"],
        ranking_snapshot=snapshot, adopted_by_command_id=command_id,
    )


def _check_archived_origins(apps, cache):
    for app in apps:
        if app.origin_position[0] >= 0:
            continue
        key = (app.edition_id, app.player_id, app.origin)
        row = cache.get(app.origin_position, {}).get(key)
        if row is None or app.application_id != row.application_id:
            raise ValueError("Archived Main application identity differs")


def _application_evidence(rt, pilot, apps, *, current=None, cache=None, portfolio_fingerprint=None, main_close=None, memo=None,
                          archived_origins=None):
    def resolution_at(position):
        if current is not None and current[0] == position:
            return current[1]
        # Main close can itself be an origin. Match the exact requested
        # position, never a week/slot claimed by receipt metadata.
        if main_close is not None and main_close[0] == position:
            resolution = main_close[1]
        else:
            proof = _entry(rt, pilot, key(position[0], "decide", position[1]),
                           portfolio_fingerprint=portfolio_fingerprint)
            resolution = proof["resolution"]
        return NativeEntryResolution.model_validate_json(canonical_bytes(resolution))

    try:
        if archived_origins:
            cache = {} if cache is None else cache
            cache.update(archived_origins)
            _check_archived_origins(apps, cache)
        if memo is not None:
            cache = {} if cache is None else cache
            for position in {a.origin_position for a in apps} - cache.keys():
                cache[position] = {(s.event_id, s.player_id, s.entry_window): s for s in _origin_evidence(
                    memo, rt, pilot, position, portfolio_fingerprint)[1]}
        return resolve_origin_submissions(apps, resolution_at, cache=cache, scope=(rt.run_id, rt.branch_id))
    except ValueError as error:
        raise G2IntegrityError("Portfolio field applicant lacks original eligibility evidence") from error


def _review_cutoffs(rt, pilot, state, life, position, apps, current_resolution, command_id):
    from beta_engine.experiment_gen2.native_commitment_review import review_cutoffs

    dates = {spec.edition_id: spec.dates() for spec in pilot.editions}
    closing_now = {spec.edition_id for spec in pilot.editions
                   if (dates[spec.edition_id]["main_close"].ordinal, spec.decision_slots_per_week) == position}
    committing_now = {spec.edition_id for spec in pilot.editions
                      if (dates[spec.edition_id]["final_commitment"].ordinal, spec.decision_slots_per_week) == position}
    if not closing_now and not committing_now:
        return {}
    current_cuts, all_main, all_final, new_final = {}, {}, {}, {}
    cache = {}
    archived = _root_main(rt, pilot)
    origins = archived.origins() if archived else {}
    for spec in pilot.editions:
        eid = spec.edition_id
        if spec.week.ordinal <= life.week.ordinal:
            continue
        main_close = (dates[eid]["main_close"].ordinal, spec.decision_slots_per_week)
        final_close = (dates[eid]["final_commitment"].ordinal, spec.decision_slots_per_week)
        if main_close > position:
            continue
        snapshot = _snapshot(rt, spec)
        if eid in closing_now or eid in committing_now:
            eligible = {identity.player_id for identity, _ in legacy._eligible(rt, life, spec.source_event())}
            final = eid in committing_now
            accepted_apps = tuple(app for app in apps if app.edition_id == eid and app.player_id in eligible
                                  and (app.status == "confirmed" if final else app.origin == "main" and app.status != "withdrawn"))
            rows = _application_evidence(rt, pilot, accepted_apps, current=(position, current_resolution),
                                         cache=cache, archived_origins=origins)
            if final and isinstance(spec, PhasePortfolioEdition):
                entry = native_phase_rankings.entry_publications(rt, spec, command_id)
                field = native_phase_rankings.phase_field(
                    spec, _entry_schedule(spec), rows, entry, as_of=life.week,
                    stage="final_commitment", decision_slot=position[1],
                )
            else:
                ranking = _ranking_authority(spec, state, snapshot, command_id)
                field = resolve_calendar_entry_field(
                    _entry_schedule(spec), ranking=ranking, submissions=rows,
                    capacity=native_qmain.entry_capacity(spec), as_of=life.week,
                    main_release=getattr(spec, "main_release", None),
                    main_offer=getattr(spec, "main_offer", None),
                    stage="final_commitment" if final else "main_close", decision_slot=position[1],
                    archived_main=(spec.bound_notice(rt), origins) if has_archived_main(spec) else None,
                )
            evidence = {"selected_main": list(field.direct_main_player_ids),
                        "ranking": snapshot.fingerprint, "position": list(position)}
            if offer := getattr(spec, "main_offer", None):
                evidence["main_offer"] = offer.cut_evidence(field)
            if release := getattr(spec, "main_release", None):
                evidence["main_release"] = release.fingerprint
                evidence["main_release_cut"] = (
                    field.main_reservation.projection_fingerprint if field.main_reservation else None
                )
            if final:
                new_final[eid] = _final_evidence(spec, field, evidence)
            else:
                current_cuts[eid] = evidence

        def prior(at, group, eid=eid, ranking_fingerprint=snapshot.fingerprint):
            command = key(0, "schedule") if at[0] < 0 else key(at[0], "decide", at[1])
            proof = _entry(rt, pilot, command)
            historical = proof.get(group, {}).get(eid)
            if (not historical or historical.get("position") != list(at)
                    or historical.get("ranking") != ranking_fingerprint):
                raise G2IntegrityError("Portfolio warning requires the exact authenticated Entry cutoff")
            return historical

        all_main[eid] = current_cuts[eid] if eid in current_cuts else prior(main_close, "main_cutoff")
        if final_close <= position:
            all_final[eid] = new_final[eid] if eid in new_final else prior(final_close, "final_commitment_fields")
    return {
        **({"main_cutoff": current_cuts} if current_cuts else {}),
        **({"final_commitment_fields": new_final} if new_final else {}),
        "cutoff_attention": review_cutoffs(pilot.editions, apps, all_main, all_final,
                                           closing_now, committing_now, schedule_positions=_slots),
    }


def _complete(spec, field):
    return (len(field.direct_main_player_ids) == field.capacity.direct_main_slots
            and len(field.qualification_player_ids) == spec.shape.qualification_entrants)


def _resolve_reviewed_wc(rt, life, spec, field, command_id):
    if spec.initial_main_wild_cards is None and spec.initial_qualification_wild_cards is None:
        return None, None
    eligible = {identity.player_id for identity, _ in legacy._eligible(rt, life, spec.source_event())}
    owned = {identity.player_id for identity in life.players}
    return _allocate_wc(spec, field, command_id, eligible, owned)


def _allocate_wc(spec, field, command_id, eligible, owned):
    main = initial_wild_cards(spec, field, command_id, eligible=eligible, owned=owned)
    qualification = initial_qualification_wild_cards(
        spec, field, command_id, main, eligible=eligible, owned=owned,
    )
    return main, qualification


def _participants(field, wild_cards=None, qualification_wild_cards=None):
    direct = set(field.direct_main_player_ids)
    if wild_cards is not None:
        direct.update(wild_cards.active_wild_card_player_ids)
    qualification = (qualification_wild_cards.qualification_player_ids if qualification_wild_cards is not None else
                     wild_cards.adjusted_qualification_player_ids if wild_cards is not None else field.qualification_player_ids)
    return direct | set(qualification)


def _check_pair(spec, own, other, theirs):
    if not own & theirs:
        return
    slots = _slots(spec.schedule(), spec.week.ordinal)
    other_slots = _slots(other.schedule(), other.week.ordinal)
    # A Qualification week can overlap another Edition's Main week even
    # when their terminal weeks differ. Inspect the actual round schedule.
    if not ({w for w, _ in slots} & {w for w, _ in other_slots}):
        return
    if (spec.availability_policy == other.availability_policy == CONCRETE_AVAILABILITY
            and spec.site_id and spec.site_id == other.site_id):
        # Being in two fields is not a double booking. Use the existing global
        # slot authority to block only when *actual* match assignments collide.
        if shared := sorted(slots & other_slots):
            return {
                "kind": "potential_schedule_overlap",
                "editions": sorted((spec.edition_id, other.edition_id)),
                "shared_planned_positions": [list(position) for position in shared],
                "players_in_both_fields": len(own & theirs),
            }
        return
    if spec.availability_policy == other.availability_policy == CONCRETE_AVAILABILITY:
        move = reviewed_transfer(spec, other, _slots) or reviewed_transfer(other, spec, _slots)
        if move is not None:
            return {
                "kind": "reviewed_separate_venue_transfer",
                "editions": sorted((spec.edition_id, other.edition_id)),
                "transfer": move.model_dump(mode="json"),
                "players_in_both_fields": len(own & theirs),
            }
    if slots & other_slots:
        reason = "share potential match slots"
    elif not spec.site_id or spec.site_id != other.site_id:
        reason = "lack reviewed movement availability"
    else:
        return
    raise ValueError(f"Unresolved player commitments: Editions {spec.edition_id} and {other.edition_id}"
                     f" {reason}. No automatic priority or sanction applied.")


def _check_finals_overlap(finals, finalists, ordinary, participants):
    final_slots = {(finals.week.ordinal, n) for n in (*finals.slot_schedule.group_slots, *finals.slot_schedule.knockout_slots)}
    if final_slots.intersection(_slots(ordinary.schedule(), ordinary.week.ordinal)) and set(finalists).intersection(participants):
        raise ValueError("Finals and ordinary Edition have conflicting committed players in shared slots")


def _require_available_draw(pilot, spec, participants, others):
    for row in others:
        if (final := pilot.finals_for(row.edition.edition_id)) is not None and row.finals_draw_evidence:
            _check_finals_overlap(final, row.field.direct_main_player_ids, spec, participants)
            continue
        if not row.canonical_binding:
            continue
        other = native_qmain.owned_edition(pilot, row.edition.edition_id)
        if other is None:
            raise G2IntegrityError("Portfolio Draw conflicts are scoped to exact owned Editions")
        warning = _check_pair(spec, participants, other, native_qmain._draw_participants(row.canonical_binding))
        if warning:
            yield warning


def _slots(schedule, week):
    return {(week, position) if isinstance(position, int) else (position.week.ordinal, position.slot)
            for position in (*schedule.qualification, *schedule.main)}


def reviewed_package(clock, *, forecast_policy=None):
    """Two owned same-site synthetic Editions with different Entry windows."""
    base = legacy.reviewed_package(clock).model_dump(mode="json")
    payload = base["entities"][0]["payload"]
    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}
    editions = []
    for code, main_start, draw, q_slots, m_slots in (
        ("a", 3, 7, [1, 2], [3, 4]), ("b", 4, 8, [5, 6], [7, 8]),
    ):
        eid = f"synthetic-portfolio-{code}"
        edition = {**payload, "schema_version": SCOPE, "edition_id": eid,
                   "name": f"Generated native portfolio {code.upper()}",
                   "week": at(9), "draw_week": at(draw), "entry_timing": {"main_open": at(main_start)},
                   "qualification_slots": q_slots, "main_slots": m_slots, "decision_slots_per_week": 2,
                   "site_id": "generated-common-site"}
        if forecast_policy is not None:
            edition["forecast_policy"] = forecast_policy.model_dump(mode="json")
        editions.append({"source_entity_id": eid, "entity_kind": SCOPE, "entity_schema_version": 1,
                         "scope": SCOPE, "payload": edition})
    return CanonicalPackageDocument.model_validate({
        **base, "package_id": "generated-automatic-portfolio-v1", "explicit_scope": [SCOPE], "entities": editions,
    })


def _chronological_authorities(rt, pilot, active):
    """Check opted-in archive prefix and active suffix against the frozen order.

    Missing ordinary Editions require an actual insufficient-field outcome or
    an authenticated confirmed archive record. Finals admission/Draw ownership
    is independently checked by verify_finals_reservation_presence before this
    function. Never change the order of a historical Saved position.
    """
    sources = pilot.schedule_sources()
    schedule_id = key(pilot.schedule_week, "schedule")
    signed = receipt(rt, schedule_id)
    if signed is None:
        if active or rt.closed["tour.editions"].base:
            raise G2IntegrityError("Chronological Portfolio lacks its Saved Schedule")
        return active
    fingerprint = pilot.fingerprint
    info = _entry_from_receipt(signed, pilot, portfolio_fingerprint=fingerprint)
    all_ids = tuple(source.edition_id for source in sources)
    if (info.get("portfolio_order_policy") != CHRONOLOGICAL_ORDER
            or info.get("scheduled_edition_ids") != list(all_ids)):
        raise G2IntegrityError("Chronological Portfolio differs from its owned Schedule order")
    active_ids = tuple(row.edition.edition_id for row in active)
    active_set = set(active_ids)
    cancelled, archive_ids = set(), []
    finals_archived = 0
    missing = {}
    for source in sources:
        eid = source.edition_id
        if eid in active_set:
            continue
        if isinstance(source, NativeFinalsReservation):
            if rt.state.week.ordinal <= source.week.ordinal:
                raise G2IntegrityError("Chronological Portfolio lacks its active Finals")
            # Full source/confirmed-result proof was performed by the Finals
            # presence verifier (including historical archive lookup).
            finals_archived += 1
            continue
        if rt.state.week.ordinal < source.draw_week.ordinal:
            raise G2IntegrityError("Chronological Portfolio lacks an upcoming Edition")
        missing[key(source.draw_week.ordinal, "draw", edition_id=eid)] = source
    # Stream each intersecting archive segment only once. Keep only the small
    # outcome projection, not the potentially large receipt (field and draw).
    outcomes = {}
    for signed_draw in rt.iter_history_receipts(missing) if missing else ():
        outcomes[signed_draw.command_id] = _entry_from_receipt(
            signed_draw, pilot, portfolio_fingerprint=fingerprint,
        ).get("outcome")
    for command_id, source in missing.items():
        eid = source.edition_id
        if command_id not in outcomes:
            raise G2IntegrityError("Automatic Entry Portfolio lacks exact Saved history")
        outcome = outcomes[command_id]
        if outcome == "insufficient_applications":
            cancelled.add(eid)
            continue
        if outcome != "drawn" or rt.state.week.ordinal <= source.week.ordinal:
            raise G2IntegrityError("Chronological Portfolio lacks its active drawn Edition")
        archive_ids.append(eid)
    histories = ({a.edition.edition_id: a for a in rt.iter_history_editions(archive_ids)}
                 if archive_ids else {})
    if set(histories) != set(archive_ids) or any(not a.result_confirmed for a in histories.values()):
        raise G2IntegrityError("Chronological Portfolio lacks its confirmed archived Edition")
    archived = [histories[eid] for eid in archive_ids]
    remaining = tuple(eid for eid in all_ids if eid not in cancelled)
    closed_count = len(archived) + finals_archived
    if (closed_count != rt.closed["tour.editions"].base
            or active_ids != remaining[closed_count:]):
        raise G2IntegrityError("Chronological Portfolio archive/active order is not a prefix/suffix")
    return (*active, *archived)


def archived_authorities(rt, pilot, active):
    if pilot.chronological_closure:
        return _chronological_authorities(rt, pilot, active)
    active_ids = {row.edition.edition_id for row in active}
    archived = []
    fingerprint = None
    for spec in pilot.editions:
        if rt.state.week.ordinal <= spec.week.ordinal or spec.edition_id in active_ids:
            continue
        if fingerprint is None:
            fingerprint = pilot.fingerprint
        row = _entry(rt, pilot, key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id),
                     portfolio_fingerprint=fingerprint)
        if row.get("outcome") == "drawn":
            historical = rt.history_edition(spec.edition_id)
            if historical is None:
                raise G2IntegrityError("Portfolio Draw lacks its Played Saved Edition")
            archived.append(historical)
        elif row.get("outcome") != "insufficient_applications":
            raise G2IntegrityError("Invalid Saved Portfolio Draw outcome")
    return (*active, *archived)


def verify_draw(rt, pilot, spec, binding, receipt_row, *, verified_rankings=None, portfolio_fingerprint=None):
    command_id = key(spec.draw_week.ordinal, "draw", edition_id=spec.edition_id)
    # The caller already authenticated this exact receipt. Don't inflate and
    # parse the same archive segment again merely to read its entry field.
    row = _entry_from_receipt(receipt_row, pilot, portfolio_fingerprint=portfolio_fingerprint)
    stage = "adopt-draw" if isinstance(spec.draw_week, PrestartWeek) else "draw"
    expected_data = PortfolioCommand(stage=stage, ordinal=1, edition_id=spec.edition_id).model_dump(mode="json")
    command = receipt_row.request.get("command", {})
    if (
        receipt_row.command_id != command_id or not receipt_row.request.get("explicit_confirmation")
        or command.get("command_id") != command_id or command.get("action") != "resolve-live-entry"
        or command.get("data") != expected_data or command.get("edition_id") is not None
        or command.get("expected_saved_head") != binding.saved_revision_id
        or row.get("outcome") != "drawn"
        or (not isinstance(spec, PhasePortfolioEdition)
            and row.get("ranking") != binding.draw_input.ranking_snapshot_fingerprint)
        or row.get("ranking") != _snapshot(rt, spec, verified_rankings=verified_rankings).fingerprint
        or receipt_row.result.get("adopted_source_plan_fingerprint") != binding.source_plan_fingerprint
    ):
        raise G2IntegrityError("Portfolio Draw differs from its signed owned plan")

    plan = reservation_plan(getattr(spec, "main_offer", None), getattr(spec, "main_release", None))
    if plan is not None:
        try:
            field = TournamentEntryField.model_validate_json(u_text(receipt_row.result["approved_field"]))
            if field.fingerprint != binding.draw_input.entry_field_fingerprint:
                raise ValueError("Main reservation field differs from the signed Draw")
            plan.verify_draw_field(field)
        except (ValueError, KeyError) as exc:
            raise G2IntegrityError("Portfolio Draw differs from its explicit Main reservation") from exc
    if _closed_at_root(spec):
        owner = portfolio_fingerprint or pilot.fingerprint
        verify_opening_notices(rt, pilot, owner)
        final = _signed_commitment(rt, pilot, spec, owner)
        if binding.draw_input.entry_field_fingerprint != final["field_fingerprint"]:
            raise G2IntegrityError("Saved W1 Draw differs from archived Final Commitment")
    if (original := _original_draw(rt, spec)) is not None:
        if (row.get("original_draw_fingerprint") != original.fingerprint or row.get("week") != 0
                or row.get("stage") != stage or binding.draw_input != original.draw_input
                or receipt_row.result.get("draw") != original.draw.model_dump(mode="json")):
            raise G2IntegrityError("Saved adoption differs from original Draw")
        command_id = draw_source_command(spec, command_id)
    main, qualification = _verify_draw_nominations(spec, binding, receipt_row, command_id)
    if isinstance(spec, PhasePortfolioEdition):
        native_phase_rankings.verify_phase_draw(
            rt, pilot, spec, binding, receipt_row, portfolio_fingerprint or pilot.fingerprint,
            main=main, qualification=qualification,
        )


def _verify_draw_nominations(spec, binding, receipt_row, command_id):
    wild_cards = q_wc = None
    if spec.initial_main_wild_cards is not None:
        try:
            field = TournamentEntryField.model_validate_json(u_text(receipt_row.result["approved_field"]))
            wild_cards = initial_wild_cards(spec, field, command_id)
            if (
                field.fingerprint != binding.draw_input.entry_field_fingerprint
                or wild_cards.fingerprint != binding.draw_input.wild_card_authority_fingerprint
                or receipt_row.result.get("initial_wild_card_authority") != wild_cards.model_dump(mode="json")
                or receipt_row.result.get("initial_rwc_available_player_ids") != remaining_reviewed_reserves(field, wild_cards)
            ):
                raise ValueError("WC authority differs")
        except (ValueError, KeyError) as exc:
            raise G2IntegrityError("Portfolio Draw differs from its signed WC/RWC scope") from exc
    elif binding.draw_input.wild_card_authority_fingerprint is not None:
        raise G2IntegrityError("Portfolio Draw has no reviewed WC/RWC configuration")

    if spec.initial_qualification_wild_cards is not None:
        try:
            field = TournamentEntryField.model_validate_json(u_text(receipt_row.result["approved_field"]))
            q_wc = initial_qualification_wild_cards(spec, field, command_id, wild_cards)
            if (
                field.fingerprint != binding.draw_input.entry_field_fingerprint
                or q_wc.fingerprint != binding.draw_input.qualification_wild_card_authority_fingerprint
                or q_wc.slot_count != binding.draw_input.qualification_wild_card_slot_count
                or q_wc.active_player_ids != binding.draw_input.qualification_wild_card_player_ids
                # v14 verifies exact post-seeding order in verify_phase_draw below.
                or (not isinstance(spec, ReservedPhasePortfolioEdition)
                    and q_wc.qualification_player_ids != binding.draw_input.qualification_player_ids)
                or receipt_row.result.get("initial_qualification_wild_card_authority") != q_wc.model_dump(mode="json")
            ):
                raise ValueError("Qualification WC authority differs")
        except (ValueError, KeyError) as exc:
            raise G2IntegrityError("Portfolio Draw differs from its signed Qualification WC scope") from exc
    elif (binding.draw_input.qualification_wild_card_authority_fingerprint is not None
          or "initial_qualification_wild_card_authority" in receipt_row.result):
        raise G2IntegrityError("Portfolio Draw has no reviewed Qualification WC configuration")
    return wild_cards, q_wc



def finals_admission_blocker(rt):
    pilot = rt.native_qmain
    if isinstance(pilot, EntryPortfolio):
        from beta_engine.experiment_gen2.native_finals_admission import DRAW_BLOCKER

        for spec in pilot.all_finals:
            if rt.state.week.ordinal < spec.cutoff_week.ordinal:
                continue
            if not has_receipt(rt, key(spec.cutoff_week.ordinal, "finals-admission")):
                return FINALS_BLOCKER
            if not has_receipt(rt, key(spec.cutoff_week.ordinal, "finals-draw")):
                return DRAW_BLOCKER
    return None


def verify_finals_reservation_presence(rt, pilot, chain, *, portfolio_fingerprint=None):
    """Authenticate Schedule, admission and Draw also after the Edition closes."""
    from beta_engine.experiment_gen2.load_readers import load_readers
    from beta_engine.experiment_gen2.native_finals_admission import _archive_batch

    # Reservations are chronological. Limit retained publications and award
    # sets to four seasons, regardless of the Run horizon. Never prefetch an
    # open/future cutoff: its signed admission may not exist yet.
    specs = pilot.all_finals
    archived = sum(rt.state.week.ordinal > spec.week.ordinal for spec in specs)

    def decided():
        return [eid for spec in specs if rt.state.week.ordinal >= spec.cutoff_week.ordinal
                for eid in spec.direct_entry_event_ids]

    with load_readers(rt, decided):
        for start in range(0, archived, 4):
            batch = specs[start:min(start + 4, archived)]
            with _archive_batch(rt, pilot, batch) as archive:
                for spec in batch:
                    _verify_finals_reservation(rt, pilot, chain, spec, archive=archive,
                                               portfolio_fingerprint=portfolio_fingerprint)
            del archive
        for spec in specs[archived:]:
            _verify_finals_reservation(rt, pilot, chain, spec, portfolio_fingerprint=portfolio_fingerprint)


def _verify_finals_reservation(rt, pilot, chain, spec, *, portfolio_fingerprint=None, archive=None):
    from beta_engine.experiment_gen2 import native_finals_admission, native_finals_draw

    schedule_id = key(pilot.schedule_week, "schedule")
    signed = receipt(rt, schedule_id)
    matches = tuple(a for a in rt.state.editions if a.edition.edition_id == spec.edition_id)
    admission_id = key(spec.cutoff_week.ordinal, "finals-admission")
    draw_id = key(spec.cutoff_week.ordinal, "finals-draw")
    admission = receipt(rt, admission_id)
    draw = receipt(rt, draw_id)
    if rt.state.week.ordinal > spec.cutoff_week.ordinal and (admission is None or draw is None):
        raise G2IntegrityError("Finals reservation cannot advance beyond its unadmitted Race cutoff or missing Draw")
    if signed is None:
        if matches or admission is not None or draw is not None or rt.state.week.ordinal > pilot.schedule_week:
            raise G2IntegrityError("Finals reservation lacks its exact Saved Schedule")
        return
    archived = rt.state.week.ordinal > spec.week.ordinal
    if archived and not matches:
        history = rt.history_edition(spec.edition_id)
        matches = (history,) if history is not None else ()
    if len(matches) != 1 or rt.state.week.ordinal < pilot.schedule_week:
        raise G2IntegrityError("Finals reservation does not match the Saved Schedule state")
    authority = matches[0]
    if archived and not authority.result_confirmed:
        raise G2IntegrityError("Closed Finals lacks its independently confirmed result")
    parent = next((header for revision, _, header in chain if revision == authority.created_saved_head), None)
    if parent is None:
        raise G2IntegrityError("Finals reservation Schedule is outside authenticated Saved ancestry")
    from beta_engine.experiment_gen2.runtime_l5 import TOUR_KEY

    frame = rt.store.get_json(parent["components"][TOUR_KEY])["frame"]
    calendar = spec.week.calendar
    position = calendar.position_at_ordinal(pilot.schedule_week)
    expected_week = RunWeekPosition(calendar=calendar, season_index=position.season_index, week=position.season_week)
    if ((frame["run_id"], frame["branch_id"]) != (rt.run_id, rt.branch_id)
            or frame["week"] != expected_week.model_dump(mode="json")):
        raise G2IntegrityError("Finals reservation Schedule has a foreign owner or week")
    verify_planned_finals(rt, pilot, native_finals_draw.planned_part(authority) if draw else authority,
                          portfolio_fingerprint=portfolio_fingerprint)
    state = rt.state
    if archived:
        from types import SimpleNamespace
        from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition

        transitions = archive.transitions if archive is not None else tuple(native_finals_admission._records(
            rt, "tour.transitions", rt.signed.transitions, CalendarTourTransition,
        ))
        ordinal = spec.announcement_week.ordinal
        ranking = rt.ranking_at(ordinal) if archive is None else archive.rankings.get(ordinal)
        state = SimpleNamespace(week=rt.state.week, transitions=transitions, rankings=(ranking,))
    verify_finals_publication(state, pilot, spec=spec)
    if admission is not None:
        if rt.state.week.ordinal < spec.cutoff_week.ordinal:
            raise G2IntegrityError("Finals admission outside the exact cutoff")
        frozen = native_finals_admission._verify_saved(
            rt, pilot, chain, admission, admission_id,
            PortfolioCommand(stage="finals-admission", ordinal=1).model_dump(mode="json"), spec=spec,
            archive=archive,
        )
        if draw is not None:
            native_finals_draw.verify_saved(
                rt, pilot, chain, draw, authority, frozen, admission_id=admission_id, command_id=draw_id,
                expected_data=PortfolioCommand(stage="finals-draw", ordinal=1).model_dump(mode="json"), spec=spec,
            )
    elif draw is not None:
        raise G2IntegrityError("Finals Draw without its Saved admission")


def verify_finals_publication(state, pilot, *, spec=None):
    """Reuse the actual Saved common notice, retained while the Edition is open."""
    from beta_engine.application.calendar_announcement_batch import CalendarAnnouncementBatch

    spec = spec if spec is not None else pilot.finals
    ids = tuple(sorted(e.edition_id for e in (*pilot.editions, *pilot.all_finals)
                       if e.announcement_week == spec.announcement_week))
    try:
        CalendarAnnouncementBatch(spec.announcement_week, ids).public_ids(state, as_of=state.week)
    except ValueError as exc:
        raise G2IntegrityError("Finals reservation lacks its exact common Saved announcement") from exc


def verify_planned_finals(rt, pilot, authority, *, portfolio_fingerprint=None):
    spec = pilot.finals_for(authority.edition.edition_id)
    schedule_week = pilot.schedule_week
    schedule_id = key(schedule_week, "schedule")
    signed = receipt(rt, schedule_id)
    command = signed.request.get("command", {}) if signed else {}
    if (
        spec is None or not signed
        or authority != CalendarEditionAuthority(
            edition=spec.planned_edition(run_id=rt.run_id, branch_id=rt.branch_id, command_id=schedule_id),
            created_command_id=schedule_id, created_saved_head=command.get("expected_saved_head") or "",
        )
        or not command.get("expected_saved_head")
        or command.get("command_id") != schedule_id or command.get("action") != "resolve-live-entry"
        or command.get("edition_id") is not None
        or command.get("data") != PortfolioCommand(stage="schedule", ordinal=1).model_dump(mode="json")
        or not signed.request.get("explicit_confirmation")
    ):
        raise G2IntegrityError("Finals reservation differs from its owned signed Schedule")
    info = _entry(rt, pilot, schedule_id, portfolio_fingerprint=portfolio_fingerprint)
    expected = ({"finals_reservation_fingerprints": {
        row.edition_id: row.fingerprint for row in pilot.all_finals}}
        if pilot.finals_reservations else {"finals_reservation_fingerprint": spec.fingerprint})
    if (info.get("week") != schedule_week or info.get("stage") != "schedule" or info.get("ordinal") != 1
            or any(info.get(k) != v for k, v in expected.items())):
        raise G2IntegrityError("Finals reservation fingerprint differs from its signed Schedule")


def verify_planned(rt, pilot, authority, signed, *, portfolio_fingerprint=None):
    if pilot.finals_for(authority.edition.edition_id) is not None:
        # The complete reservation presence check also verifies this authority.
        verify_planned_finals(rt, pilot, authority, portfolio_fingerprint=portfolio_fingerprint)
        return
    spec = native_qmain.owned_edition(pilot, authority.edition.edition_id)
    schedule_week = pilot.schedule_week
    schedule_id = key(schedule_week, "schedule")
    command = signed.request.get("command", {}) if signed else {}
    if (
        not signed or signed.command_id != schedule_id
        or spec is None or isinstance(spec, OpeningPortfolioEdition)
        or authority.canonical_binding is not None or authority.draft_promotion is not None
        or authority.edition != _planned_edition(spec) or authority.created_command_id != schedule_id
        or authority.created_saved_head != command.get("expected_saved_head")
        or command.get("command_id") != schedule_id or command.get("action") != "resolve-live-entry"
        or command.get("edition_id") is not None
        or command.get("data") != PortfolioCommand(stage="schedule", ordinal=1).model_dump(mode="json")
        or not signed.request.get("explicit_confirmation")
        or _entry_from_receipt(signed, pilot, portfolio_fingerprint=portfolio_fingerprint).get("week") != schedule_week
    ):
        raise G2IntegrityError("Portfolio planning differs from its owned signed Schedule")
