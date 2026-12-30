"""Versioned edition sources and their geometry checks for native Entry portfolios."""

from typing import ClassVar, Literal
from weakref import ref

from pydantic import Field, StrictInt, model_validator

from beta_engine.domain.calendar.prestart_week import PrestartWeek
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource, SeededOpeningEvent
from beta_engine.domain.tournaments.configured_qmain import (
    SYNTHETIC_WC_OVERRIDE, PADDED_BINDING_SCHEMA, PADDED_SOURCE_SCHEMA, PADDED_TEMPLATE,
    CROSS_BINDING_SCHEMA, CROSS_SOURCE_SCHEMA, CROSS_TEMPLATE, PaddedConfiguredQMainGeometry,
    EXPLICIT_SCHEDULE_KEY, EXPLICIT_SCHEDULE_VERSION,
    GENERAL_GEOMETRY_KEY, GENERAL_GEOMETRY_VERSION, GeneralConfiguredQMainGeometry, SEED_RULE_KEY, VALIDITY_KEY,
    REVIEWED_MAIN_WC_OVERRIDE, REVIEWED_QUALIFICATION_WC_OVERRIDE,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, PrestartEntryTiming, resolve_entry_timing,
)
from beta_engine.domain.tournaments.entry_timing_template import EntryTimingTemplateProjection
from beta_engine.domain.tournaments.phase_rankings import PhaseRankingTemplate
from beta_engine.domain.tournaments.main_reservation_offer import MainReservationOffer, reservation_scope
from beta_engine.domain.tournaments.main_reservation_release import MainReservationRelease
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.domain.tournaments.public_entry_forecast import (
    PublicEntryForecastPolicy,
)
from beta_engine.domain.tournaments.draw_input_authority import QualificationSeedRule
from beta_engine.experiment_gen2.native_entry_declines import MainCloseDeclines
from beta_engine.experiment_gen2.native_joint_entry import JointEntryChoice
from beta_engine.experiment_gen2 import native_auto_entry as legacy
from beta_engine.experiment_gen2 import native_phase_rankings, native_qmain
from beta_engine.experiment_gen2.native_commitment_review import ReviewedTransfer
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    SyntheticInitialWildCards, ReviewedInitialMainWildCards, ReviewedInitialQualificationWildCards,
    ReviewedInitialWildCardFieldPositions, ReviewedInitialWildCardFieldPositionsV2,
)

_DATES = {}  # id of an Edition: (weak reference to it, its timing, its first play, the resolved dates)


def _forget_dates(name, gone):
    if name in _DATES and _DATES[name][0] is gone:
        del _DATES[name]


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
CONCRETE_AVAILABILITY = "concrete-same-venue-slots.v1"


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
        """Every overview and decision asks all planned Editions, and the reviewed package never changes."""
        timing, play = self.entry_timing, self.first_play
        known = _DATES.get(id(self))
        if known is None or known[0]() is not self or known[1] is not timing or known[2] is not play:
            name = id(self)
            known = _DATES[name] = (ref(self, lambda gone: _forget_dates(name, gone)), timing, play,
                                    resolve_entry_timing(timing, play))
        return dict(known[3])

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
        self._check_initial_allocation()
        dates = self.dates()
        self._check_transfer_sources()
        if not self._notice_in_time(dates) or not self._draw_in_time(dates):
            raise ValueError("Portfolio requires reviewed notice, entry, commitment, draw and play chronology")
        return self

    def _check_initial_allocation(self):
        if self.synthetic_initial_wild_cards is not None and (
                self.cross_week or self.shape.main_entrants != 4 or not self.edition_id.startswith("synthetic-")
        ):
            raise ValueError("Explicit initial WC/RWC only supports the generated same-week four-player Main Draw")
        if self.wild_card_slots and self.forecast_policy is not None:
            # Neither signed experimental forecast establishes how a reviewed
            # initial WC availability list becomes public to players.
            raise ValueError("Synthetic initial WC/RWC and Entry forecasting require separate package proofs")

    def _check_transfer_sources(self):
        ids = tuple(row.from_edition_id for row in self.reviewed_transfers)
        if (ids != tuple(sorted(set(ids))) or (ids and self.availability_policy != CONCRETE_AVAILABILITY)):
            raise ValueError("Reviewed transfers require exact unique sources and the explicit availability policy")

    def _notice_in_time(self, dates):
        announced = self.announcement_week.ordinal
        return (self.requires_opening_notice or announced >= 1) and announced < dates["main_open"].ordinal

    def _draw_in_time(self, dates):
        override = self.entry_timing.ranking_publication_override
        return (
            self.draw_week.calendar == self.week.calendar
            and dates["qualification_close"].ordinal < self.draw_week.ordinal < self.first_play.ordinal
            and dates["final_commitment"] == dates["qualification_close"]
            and (override is None or override.ordinal <= dates["main_close"].ordinal)
        )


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

    def _owns_round_dates(self, schedule):
        if schedule.calendar != self.week.calendar or not schedule.qualification:
            return False
        if schedule.main[-1].week != self.week:
            return False
        first = schedule.qualification[0].week.ordinal
        if not self.permits_same_week and first >= self.week.ordinal:
            return False
        return self.announcement_week.ordinal < first

    def _owns_round_slots(self, schedule):
        return (tuple(row.slot for row in schedule.qualification) == self.qualification_slots
                and tuple(row.slot for row in schedule.main) == self.main_slots)

    def schedule(self):
        schedule = self.round_schedule
        if not self._owns_round_dates(schedule) or not self._owns_round_slots(schedule):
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
    joint_entry: JointEntryChoice | None = Field(default=None, exclude_if=lambda value: value is None)
    main_close_declines: MainCloseDeclines | None = Field(default=None, exclude_if=lambda value: value is None)
    result_validity_weeks: int | None = Field(default=None, ge=1, exclude_if=lambda v: v is None)
    main_release: MainReservationRelease | None = Field(default=None, exclude_if=lambda v: v is None)
    main_offer: MainReservationOffer | None = Field(default=None, exclude_if=lambda v: v is None)
    permits_same_week: ClassVar[bool] = True
    portfolio_order_policy: Literal["terminal_week_then_edition_id.v1"] | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )

    @model_validator(mode="after")
    def check_decline_scope(self):
        if self.main_close_declines is not None and self.joint_entry is not None:
            raise ValueError("JOINT_ENTRY_CONFLICTING_CHOICES")
        if (self.main_close_declines or self.joint_entry) and (
            self.schema_version not in (GENERAL_KIND, SEEDED_KIND, PHASE_KIND, SEEDED_PHASE_KIND)
            or self.availability_policy != CONCRETE_AVAILABILITY
            or self.main_release or self.main_offer or self.forecast_policy
            or self.initial_main_wild_cards or self.initial_qualification_wild_cards
        ):
            prefix = "JOINT_ENTRY" if self.joint_entry else "MAIN_DECLINES"
            raise ValueError(f"{prefix}_REQUIRE_LIVE_ORDINARY_FIELD")
        return self

    @model_validator(mode="after")
    def check_main_release(self):
        scope = reservation_scope(self)
        if scope is None:
            return self
        if not self._allows_reservation(scope) or not self._matches_reserved_field(scope.template):
            raise ValueError("NATIVE_MAIN_RELEASE_GEOMETRY")
        return self

    def _allows_reservation(self, scope):
        return (
            self.schema_version == GENERAL_KIND
            and self.availability_policy == CONCRETE_AVAILABILITY
            and self.edition_id == scope.edition.edition_id
            and self.synthetic_initial_wild_cards is None
            and not scope.template.main_wild_cards
        )

    def _matches_reserved_field(self, template):
        geometry = self.geometry
        return (
            geometry.main_entrants == template.main_entrants
            and geometry.main_seed_count == template.main_seeds
            and geometry.qualification_entrants == sum(template.qualification_sections)
            and geometry.qualifier_spots == len(template.qualification_sections)
        )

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
        if not self._matches_phase_edition(timing) or not self._matches_phase_places():
            raise ValueError("PHASE_RANKING_SOURCE_MISMATCH")
        return self

    def _matches_phase_edition(self, timing):
        source = self.phase_timing
        return (
            source.edition.edition_id == self.edition_id and source.first_play == self.first_play
            and timing == self.entry_timing and self.round_schedule.fingerprint == source.edition.schedule_fingerprint
            and self._matches_phase_dates(source.nominal_ordinals)
        )

    def _matches_phase_dates(self, dates):
        return (
            self.announcement_week.ordinal == dates.announcement and self.draw_week.ordinal == dates.draw
            and dates.final_commitment == dates.qualification_close
        )

    def _matches_phase_places(self):
        return (
            self.phase_policy.requires_reviewed_places == self.reviewed_places
            and (not self.wild_card_slots or self.reviewed_places)
            and self.forecast_policy is None
        )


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
        self._check_opening_history(timing, expected, live)
        if (self.opening_notice.event_id != self.edition_id
                or self.announcement_week != timing.announcement or self.draw_week != timing.draw
                or not self._live_dates_match(live, expected)
                or self._has_unsupported_opening_policy()):
            raise ValueError("Opening notice requires its exact ordinary live Entry window")
        return self

    def _check_opening_history(self, timing, expected, live):
        notice = self.opening_notice
        if notice.commitment and notice.commitment.slot != self.decision_slots_per_week:
            raise ValueError("OPENING_COMMITMENT_POSITION")
        if notice.prior is not None:
            self._check_prior_slots(timing, notice.archived_slots)
            return
        if isinstance(self.entry_timing, PrestartEntryTiming):
            raise ValueError("OPENING_HISTORICAL_PUBLICATION_REQUIRED")
        if notice.archived_main:
            self._check_archived_main(live["main_open"], notice.archived_main)
            expected["main_open"] = live["main_open"]

    def _check_prior_slots(self, timing, slots):
        if self.entry_timing != timing or any(s.slot > self.decision_slots_per_week for s in slots):
            raise ValueError("OPENING_HISTORICAL_PUBLICATION_SCOPE")

    def _check_archived_main(self, main_open, slots):
        if main_open.ordinal != 0 or any(s.slot > self.decision_slots_per_week for s in slots):
            raise ValueError("OPENING_ARCHIVED_MAIN_SCOPE")

    @staticmethod
    def _live_dates_match(live, expected):
        return all(live[k] == v for k, v in expected.items() if k not in ("draw", "announcement"))

    def _has_unsupported_opening_policy(self):
        # v11 uses the ordinary signed transfer checks. Preserve the v10 restriction.
        legacy_transfer = self.schema_version == OPENING_KIND and (self.availability_policy or self.reviewed_transfers)
        return bool(self.forecast_policy or legacy_transfer or self.portfolio_order_policy)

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
    reviewed_initial_main_wild_cards: (
        ReviewedInitialMainWildCards
        | ReviewedInitialWildCardFieldPositions
        | ReviewedInitialWildCardFieldPositionsV2
        | None
    ) = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    reviewed_initial_qualification_wild_cards: (
        ReviewedInitialQualificationWildCards
        | ReviewedInitialWildCardFieldPositions
        | ReviewedInitialWildCardFieldPositionsV2
    )

    @property
    def initial_qualification_wild_cards(self):
        return self.reviewed_initial_qualification_wild_cards

    @model_validator(mode="after")
    def check_reviewed_qualification_wild_cards(self):
        main = self.initial_main_wild_cards
        if (
            isinstance(main, (ReviewedInitialWildCardFieldPositions, ReviewedInitialWildCardFieldPositionsV2))
            and main.explicitly_unavailable
        ):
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
    reviewed_initial_main_wild_cards: ReviewedInitialMainWildCards | ReviewedInitialWildCardFieldPositions | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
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
        self._check_qualification_fill(q)
        self._check_main_seed_binding()
        self.qualification_seed_rule.check_geometry(
            event_id=self.edition_id, sections=self.shape.qualifier_spots,
            players=self.shape.qualification_entrants, wild_cards=len(q.nominees) if q else 0,
        )
        return self

    def _check_qualification_fill(self, qualification_cards) -> None:
        if not self.qualification_seed_rule.qualification_fill_policy:
            return
        live_format = self.schema_version in (SEEDED_KIND, SEEDED_PHASE_KIND)
        if not live_format or self.availability_policy != CONCRETE_AVAILABILITY:
            raise ValueError("Q_BYES_REQUIRE_LIVE_DIRECT_FIELD")
        if any((self.wild_card_slots, qualification_cards, self.main_release, self.main_offer)):
            raise ValueError("Q_BYES_REQUIRE_LIVE_DIRECT_FIELD")

    def _check_main_seed_binding(self) -> None:
        if self.qualification_seed_rule.main_binding is None:
            return
        if self.geometry.main_seed_count is not None:
            raise ValueError("MAIN_SEED_DUPLICATE_SOURCE")
        self.qualification_seed_rule.main_count(
            self.shape.standard_main_seeds, entrants=self.shape.main_entrants, wild_cards=self.wild_card_slots,
        )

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
