"""Reviewed synthetic Q/Main sources in deliberately bounded parentless L5 Runs."""

from dataclasses import dataclass
from typing import ClassVar, Literal

from pydantic import Field, StrictInt, model_validator

from beta_engine.application.calendar_tour_service import CalendarTourService
from beta_engine.application.native_canonical_draw_adoption import edition_from_saved_plan
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.turn_pro import require_professional_for_entry
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.canonical_records import dumped_hash
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.domain.tournaments.configured_qmain import (
    BINDING_SCHEMA, CATEGORY, CONFIGURED_BINDINGS, CROSS_BINDING_SCHEMA, CROSS_SCHEDULE_KEY,
    CROSS_SOURCE_SCHEMA, CROSS_TEMPLATE, PADDED_BINDING_SCHEMA, PADDED_SOURCE_SCHEMA,
    PADDED_TEMPLATE, SOURCE_SCHEMA, TEMPLATE, ConfiguredQMainGeometry, PaddedConfiguredQMainGeometry,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TEMPLATE_DRAW, TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldCapacity,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.fax_reference_player_draw import FaxReferencePlayerDraw
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, KnockoutRunSchedule
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    validate_ranked_publication_week,
)
from beta_engine.domain.tournaments.ranking_snapshot_authority import TournamentRankingSnapshotAuthority
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

SCOPE = "native_qmain_edition"
MIXED_SCOPE = "native_qmain_mixed_pair.v1"
MIXED_CAMPAIGN_SCOPE = "native_qmain_mixed_campaign.v1"
REVIEWED_CAMPAIGN_SCOPE = "native_qmain_reviewed_campaign.v1"
MAX_REVIEWED_CAMPAIGN_GROUPS = 12
MIXED_GEOMETRY_SCOPE = "native_qmain_mixed_geometry_pair.v1"
PADDED_PAIR_SCOPE = "native_qmain_padded_pair.v1"
KIND = "native_qmain_edition.v1"
ADOPT = "native_qmain_adoption.v1"
KIND_V2 = "native_qmain_edition.v2"
ADOPT_V2 = "native_qmain_adoption.v2"
CROSS_KIND = "native_qmain_edition.v3"
CROSS_ADOPT = "native_qmain_adoption.v3"
PADDED_KIND = "native_qmain_edition.v4"
PADDED_ADOPT = "native_qmain_adoption.v4"
BINDING = "native_canonical_draw_binding.v2"
NATIVE_QMAIN_BINDINGS = CONFIGURED_BINDINGS | {BINDING}


class NativeQMainSpec(FrozenInput):
    configured: ClassVar[bool] = False
    allows_prior_season_announcement: ClassVar[bool] = False
    requires_opening_notice: ClassVar[bool] = False
    cross_week: ClassVar[bool] = False
    source_schema: ClassVar[str] = "native_synthetic_qmain_player_draw.v1"
    binding_schema: ClassVar[str] = BINDING
    template_id: ClassVar[str] = "native_gen2_qmain_pilot_v1"
    category_id: ClassVar[str] = "SYNTHETIC_GEN2_PILOT"

    schema_version: Literal["native_qmain_edition.v1"]
    edition_id: str = Field(pattern=r"^synthetic-[a-z0-9][a-z0-9-]{0,62}$")
    name: str = Field(min_length=1, max_length=160)
    week: RunWeekPosition
    announcement_week: RunWeekPosition
    seed: StrictInt = Field(ge=0, le=2**63 - 1)
    qualification_slots: tuple[StrictInt, ...]
    main_slots: tuple[StrictInt, ...]
    point_table: dict[str, StrictInt]

    @model_validator(mode="after")
    def check_scope(self):
        validate_ranked_publication_week(self.week, configured=self.configured)
        if (
            self.announcement_week.calendar != self.week.calendar
            or (not self.requires_opening_notice and (
                not 0 < self.announcement_week.ordinal < self.week.ordinal
                if self.allows_prior_season_announcement
                else (self.announcement_week.season_index != self.week.season_index
                      or not 1 < self.announcement_week.week < self.week.week)
            ))
        ):
            raise ValueError("Synthetic Q/Main needs a future announcement in its exact Run season")
        schedule = self.schedule()
        shape = self.shape
        if len(schedule.qualification) != shape.qualification_rounds or len(schedule.main) != shape.main_rounds:
            raise ValueError("Native Q/Main schedule must cover every round of its reviewed geometry")
        main, q = shape.main_points_stages, shape.qualification_points_stages
        if (
            set(self.point_table) != set((*main, *q))
            or any(value < 0 for value in self.point_table.values())
            or any(self.point_table[a] < self.point_table[b] for a, b in zip(main, main[1:]))
            or self.point_table[q[0]] < self.point_table[q[1]]
        ):
            raise ValueError("Synthetic Q/Main needs its exact descending Main and Qualification point tables")
        return self

    @property
    def fingerprint(self):
        return dumped_hash(self)

    @property
    def shape(self):
        return ConfiguredQMainGeometry(main_entrants=8, qualification_entrants=4, qualifier_spots=2)

    def schedule(self):
        return NativeCanonicalRoundSchedule(qualification=self.qualification_slots, main=self.main_slots)

    def source_event(self):
        date, shape = self.week.calendar_position, self.shape
        return SeasonCalendarEvent(
            event_id=self.edition_id,
            season=self.week.calendar.start_year + self.week.season_index,
            season_week=self.week.week,
            calendar_year=date.calendar_year,
            year_week=date.year_week,
            template_id=self.template_id,
            event_name=self.name,
            category=self.category_id,
            host_country="ZZZ",
            region="synthetic",
            main_draw_size=shape.main_entrants,
            qualification_draw_size=shape.qualification_entrants,
            qualifier_spots=shape.qualifier_spots,
            byes=shape.main_byes,
            seeds_count=_main_seeds(self),
            ranking_status="ranked",
            ranking_configuration_legacy=False,
            ranking_points_table=dict(self.point_table),
            event_level_overrides={
                "native_announcement_week": self.announcement_week.model_dump(mode="json"),
                **({CROSS_SCHEDULE_KEY: self.schedule().model_dump(mode="json")} if self.cross_week else {}),
            },
            **({"duration_in_season_weeks": self.week.ordinal - self.qualification_week.ordinal + 1,
                "start_season_week": self.qualification_week.week}
               if self.cross_week else {}),
            calendar_fingerprint=self.fingerprint,
        )


class ConfiguredNativeQMainSpec(NativeQMainSpec):
    configured: ClassVar[bool] = True
    source_schema: ClassVar[str] = SOURCE_SCHEMA
    binding_schema: ClassVar[str] = BINDING_SCHEMA
    template_id: ClassVar[str] = TEMPLATE
    category_id: ClassVar[str] = CATEGORY

    schema_version: Literal["native_qmain_edition.v2"]
    geometry: ConfiguredQMainGeometry

    @property
    def shape(self):
        return self.geometry


class PaddedNativeQMainSpec(ConfiguredNativeQMainSpec):
    source_schema: ClassVar[str] = PADDED_SOURCE_SCHEMA
    binding_schema: ClassVar[str] = PADDED_BINDING_SCHEMA
    template_id: ClassVar[str] = PADDED_TEMPLATE

    schema_version: Literal["native_qmain_edition.v4"]
    geometry: PaddedConfiguredQMainGeometry


class CrossWeekNativeQMainSpec(ConfiguredNativeQMainSpec):
    cross_week: ClassVar[bool] = True
    source_schema: ClassVar[str] = CROSS_SOURCE_SCHEMA
    binding_schema: ClassVar[str] = CROSS_BINDING_SCHEMA
    template_id: ClassVar[str] = CROSS_TEMPLATE

    schema_version: Literal["native_qmain_edition.v3"]
    qualification_week: RunWeekPosition

    @model_validator(mode="after")
    def check_scope(self):
        if self.qualification_week.season_index != self.week.season_index:
            raise ValueError(
                "Cross-week Q/Main supports one consecutive same-season W52 pilot; "
                "a Tournament Edition cannot cross a Run season boundary"
            )
        return super().check_scope()

    def schedule(self):
        q, main = self.qualification_week, self.week
        if (
            main.calendar.weeks_per_year != 52
            or q.calendar != main.calendar
            or q.season_index != main.season_index
            or q.ordinal + 1 != main.ordinal
            or self.announcement_week.ordinal >= q.ordinal
            or (self.shape.main_entrants, self.shape.qualification_entrants, self.shape.qualifier_spots) != (4, 4, 1)
        ):
            raise ValueError("Cross-week Q/Main supports one consecutive same-season W52 pilot after announcement")
        return KnockoutRunSchedule(
            calendar=main.calendar,
            qualification=tuple(KnockoutRoundPosition(week=q, slot=slot) for slot in self.qualification_slots),
            main=tuple(KnockoutRoundPosition(week=main, slot=slot) for slot in self.main_slots),
        )


@dataclass(frozen=True, slots=True)
class NativeQMainPair:
    """One bounded Category, two independently adopted configured Editions."""

    configured: ClassVar[bool] = True
    cross_week: ClassVar[bool] = False
    member_kind: ClassVar[str] = KIND_V2
    member_geometry: ClassVar[tuple[int, int, int]] = (4, 4, 1)
    editions: tuple[ConfiguredNativeQMainSpec, ...]

    def __post_init__(self):
        if len(self.editions) != 2 or any(
            edition.schema_version != self.member_kind
            or (edition.shape.main_entrants, edition.shape.qualification_entrants, edition.shape.qualifier_spots)
            != self.member_geometry
            or edition.week.calendar.weeks_per_year != 52
            for edition in self.editions
        ):
            shape = "/".join(map(str, self.member_geometry))
            raise ValueError(f"A native Q/Main pair needs exactly two configured same-week W52 {shape} Editions")
        a, b = self.editions
        if (
            a.edition_id >= b.edition_id
            or a.week != b.week
            or a.announcement_week != b.announcement_week
            or a.schedule() != b.schedule()
        ):
            raise ValueError("A native Q/Main pair requires distinct IDs and exactly matching play and review weeks/slots")

    @property
    def review_week(self):
        announced = self.editions[0].announcement_week
        review = announced.calendar.position_at_ordinal(announced.ordinal - 1)
        return RunWeekPosition(
            calendar=announced.calendar, season_index=review.season_index, week=review.season_week,
        )

    @property
    def population(self):
        return sum(edition.shape.population for edition in self.editions)


@dataclass(frozen=True, slots=True)
class NativeQMainPaddedPair(NativeQMainPair):
    """Two v4 sources may share one W52 week only through this explicit owner."""

    member_kind: ClassVar[str] = PADDED_KIND
    member_geometry: ClassVar[tuple[int, int, int]] = (13, 12, 4)


@dataclass(frozen=True, slots=True)
class NativeQMainMixedPair(NativeQMainPair):
    """An explicitly admitted W52 overlap with one Main after the shared Q week."""

    cross_week: ClassVar[bool] = True
    ordinary_geometry: ClassVar[tuple[int, int, int]] = (4, 4, 1)

    def _checked_sources(self):
        if (
            len(self.editions) != 2
            or tuple(sorted(source.schema_version for source in self.editions)) != (KIND_V2, CROSS_KIND)
            or any(source.week.calendar.weeks_per_year != 52 for source in self.editions)
        ):
            raise ValueError("A mixed Q/Main pair needs one ordinary and one cross-week W52 4/4/1 Edition source")
        a, b = self.editions
        cross = a if a.cross_week else b
        ordinary = b if a.cross_week else a
        shape = ordinary.shape
        if (shape.main_entrants, shape.qualification_entrants, shape.qualifier_spots) != self.ordinary_geometry:
            raise ValueError("The ordinary Edition differs from its reviewed mixed geometry")
        if (
            a.edition_id >= b.edition_id
            or not isinstance(cross, CrossWeekNativeQMainSpec)
            or cross.qualification_week != ordinary.week
            or cross.announcement_week != ordinary.announcement_week
        ):
            raise ValueError("A mixed Q/Main pair needs distinct IDs and exactly matching Qualification and review slots")
        return ordinary, cross

    def __post_init__(self):
        ordinary, cross = self._checked_sources()
        if cross.qualification_slots != ordinary.qualification_slots:
            raise ValueError("A mixed Q/Main pair needs distinct IDs and exactly matching Qualification and review slots")

    def _positions_in_shared_week(self, source):
        return source.qualification_slots

    def owns_shared_slot(self, slot):
        """Only this package's two reviewed authorities may share an original slot."""
        sources = {source.edition_id: source for source in self.editions}
        if len(slot.authorities) != 2 or {a.edition.edition_id for a in slot.authorities} != sources.keys():
            return False
        for authority in slot.authorities:
            source = sources[authority.edition.edition_id]
            binding = authority.canonical_binding
            week = source.qualification_week if source.cross_week else source.week
            if (
                binding is None
                or binding.schema_version != source.binding_schema
                or binding.calendar_projection_fingerprint != source.fingerprint
                or binding.schedule != source.schedule()
                or slot.week != week
                or slot.number not in self._positions_in_shared_week(source)
            ):
                return False
        return True


@dataclass(frozen=True, slots=True)
class NativeQMainMixedGeometryPair(NativeQMainMixedPair):
    """Existing 8/4/2 ordinary Q/Main beside existing 4/4/1 cross-week play."""

    ordinary_geometry: ClassVar[tuple[int, int, int]] = (8, 4, 2)

    def __post_init__(self):
        ordinary, cross = self._checked_sources()
        if cross.qualification_slots != (*ordinary.qualification_slots, ordinary.main_slots[0]):
            raise ValueError("The mixed geometry needs shared Q/Q and Main/Q slots in the exact order")

    def _positions_in_shared_week(self, source):
        return source.qualification_slots if source.cross_week else (*source.qualification_slots, *source.main_slots)


@dataclass(frozen=True, slots=True)
class NativeQMainTwoSeason:
    """Two independent overlaps, in the first two W52 years of the same Category."""

    configured: ClassVar[bool] = True
    cross_week: ClassVar[bool] = False
    groups: tuple[NativeQMainPair, ...]

    def __post_init__(self):
        if (
            len(self.groups) != 2
            or len({source.edition_id for source in self.editions}) != 4
            or len({source.week.calendar for source in self.editions}) != 1
            or any(
                any(source.week.season_index != year or source.week.week != play_week
                    or source.announcement_week.week != play_week - 1
                    for source in group.editions)
                for year, (group, play_week) in enumerate(zip(self.groups, (4, 5), strict=True))
            )
        ):
            raise ValueError("A two-season Q/Main source needs distinct W52 pairs at S1 W4 and S2 W5")

    @property
    def editions(self):
        return tuple(edition for group in self.groups for edition in group.editions)

    @property
    def population(self):
        return max(group.population for group in self.groups)


@dataclass(frozen=True, slots=True)
class NativeQMainMixedCampaign:
    """Three separately reviewed, non-overlapping mixed pair windows."""

    configured: ClassVar[bool] = True
    cross_week: ClassVar[bool] = True
    groups: tuple[NativeQMainMixedPair, ...]

    def __post_init__(self):
        if (
            len(self.groups) != 3
            or any(not isinstance(group, NativeQMainMixedPair) for group in self.groups)
            or len({source.edition_id for source in self.editions}) != 6
            or len({source.week.calendar for source in self.editions}) != 1
            or any(source.week.season_index != 0 for source in self.editions)
        ):
            raise ValueError("A mixed campaign needs exactly three distinct pairs in one first W52 season")
        if any(
            max(source.week.ordinal for source in earlier.editions) >= later.review_week.ordinal
            for earlier, later in zip(self.groups, self.groups[1:])
        ):
            raise ValueError("Mixed campaign windows must finish before the next pair review")

    @property
    def editions(self):
        return tuple(edition for group in self.groups for edition in group.editions)

    @property
    def population(self):
        return max(group.population for group in self.groups)

    def owns_shared_slot(self, slot):
        return any(group.owns_shared_slot(slot) for group in self.groups)


REVIEWED_GROUP_TEMPLATES = {
    NativeQMainPair: "same-week-standard.v1",
    NativeQMainPaddedPair: "same-week-padded.v1",
    NativeQMainMixedPair: "shared-qualification.v1",
    NativeQMainMixedGeometryPair: "shared-qualification-main.v1",
}


def reviewed_group(editions):
    """Match one independently reviewed topology; never synthesize sporting rules."""
    candidates = []
    for template in REVIEWED_GROUP_TEMPLATES:
        try:
            candidates.append(template(editions))
        except ValueError:
            continue
    if len(candidates) != 1:
        raise ValueError("Campaign window must match exactly one reviewed Q/Main template")
    return candidates[0]


@dataclass(frozen=True, slots=True)
class NativeQMainReviewedCampaign:
    """Bounded composition of existing templates without new Match/Draw semantics."""

    configured: ClassVar[bool] = True
    groups: tuple[NativeQMainPair, ...]

    def __post_init__(self):
        if (
            not 2 <= len(self.groups) <= MAX_REVIEWED_CAMPAIGN_GROUPS
            or any(type(group) not in REVIEWED_GROUP_TEMPLATES for group in self.groups)
            or len({source.edition_id for source in self.editions}) != 2 * len(self.groups)
            or len({source.week.calendar for source in self.editions}) != 1
        ):
            raise ValueError("Reviewed campaign requires two to twelve distinct owned W52 pair windows")
        if any(
            max(source.week.ordinal for source in earlier.editions) >= later.review_week.ordinal
            for earlier, later in zip(self.groups, self.groups[1:])
        ):
            raise ValueError("Reviewed campaign windows must finish before the next pair review")

    @property
    def editions(self):
        return tuple(edition for group in self.groups for edition in group.editions)

    @property
    def population(self):
        return max(group.population for group in self.groups)

    @property
    def cross_week(self):
        return any(group.cross_week for group in self.groups)

    def owns_shared_slot(self, slot):
        return any(group.cross_week and group.owns_shared_slot(slot) for group in self.groups)


QMAIN_MIXED_COMPOSITIONS = (NativeQMainMixedPair, NativeQMainMixedCampaign, NativeQMainReviewedCampaign)
QMAIN_COMPOSITIONS = (NativeQMainPair, NativeQMainTwoSeason, NativeQMainMixedCampaign, NativeQMainReviewedCampaign)
QMAIN_PACKAGES = (NativeQMainSpec, *QMAIN_COMPOSITIONS)


def pair_groups(pilot):
    from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio

    if isinstance(pilot, EntryPortfolio):
        return ()
    if isinstance(pilot, (NativeQMainTwoSeason, NativeQMainMixedCampaign, NativeQMainReviewedCampaign)):
        return pilot.groups
    return (pilot,) if isinstance(pilot, NativeQMainPair) else ()


def pair_group_for(pilot, edition_id):
    return next((group for group in pair_groups(pilot)
                 if any(source.edition_id == edition_id for source in group.editions)), None)


def owned_edition(pilot, edition_id):
    if isinstance(pilot, QMAIN_COMPOSITIONS):
        return next((edition for edition in pilot.editions if edition.edition_id == edition_id), None)
    if isinstance(pilot, NativeQMainSpec) and pilot.edition_id == edition_id:
        return pilot
    return None


def pair_review_blocker(runtime):
    group = next((g for g in pair_groups(runtime.native_qmain) if runtime.state.week == g.review_week), None)
    if group is None:
        return None
    reviewed = {authority.edition.edition_id for authority in runtime.signed.editions}
    missing = tuple(edition.edition_id for edition in group.editions if edition.edition_id not in reviewed)
    return "configured_pair_saved_approval_required:" + ",".join(missing) if missing else None


def _draw_participants(binding):
    inputs = binding.draw_input
    return {*inputs.direct_main_player_ids, *inputs.qualification_player_ids, *inputs.wild_card_player_ids}


def _verify_pair_approval_source(runtime, group, authority, selected, matched_source, owners, bases):
    from beta_engine.experiment_gen2.runtime_l5 import TOUR_KEY

    base_revision = authority.canonical_binding.saved_revision_id
    if base_revision in bases or owners.intersection(selected):
        raise G2IntegrityError("Configured Q/Main pair approval reused a Saved base or an entrant")
    # Read the content-addressed Tour frame of the exact reviewed pre-Save
    # authority, not the current pointer or a user-supplied calendar.
    tour_manifest = runtime.store.get_json(matched_source["components"][TOUR_KEY])
    frame = tour_manifest["frame"]
    if (
        frame["week"] != group.review_week.model_dump(mode="json")
        or (frame["run_id"], frame["branch_id"]) != (runtime.run_id, runtime.branch_id)
    ):
        raise G2IntegrityError("Configured Q/Main pair approval differs from the exact shared review week/owner")
    owners.update(selected)
    bases.add(base_revision)


class NativeQMainAdoption(FrozenInput):
    schema_version: Literal["native_qmain_adoption.v1"]
    edition_id: str
    player_ids: tuple[str, ...] = Field(min_length=10, max_length=10)

    @model_validator(mode="after")
    def distinct_players(self):
        if len(set(self.player_ids)) != 10 or not all(self.player_ids):
            raise ValueError("Select exactly ten distinct owned professional players")
        return self


class ConfiguredNativeQMainAdoption(NativeQMainAdoption):
    schema_version: Literal["native_qmain_adoption.v2"]
    player_ids: tuple[str, ...] = Field(min_length=7, max_length=10)

    @model_validator(mode="after")
    def distinct_players(self):
        if len(set(self.player_ids)) != len(self.player_ids) or not all(self.player_ids):
            raise ValueError("Configured Q/Main requires distinct owned professional players")
        return self


class CrossWeekNativeQMainAdoption(ConfiguredNativeQMainAdoption):
    schema_version: Literal["native_qmain_adoption.v3"]



class PaddedNativeQMainAdoption(ConfiguredNativeQMainAdoption):
    schema_version: Literal["native_qmain_adoption.v4"]
    player_ids: tuple[str, ...] = Field(min_length=21, max_length=21)


_ADOPTION_BY_KIND = {
    KIND: NativeQMainAdoption,
    KIND_V2: ConfiguredNativeQMainAdoption,
    CROSS_KIND: CrossWeekNativeQMainAdoption,
    PADDED_KIND: PaddedNativeQMainAdoption,
}


def _read_adoption(spec, raw):
    model = _ADOPTION_BY_KIND[spec.schema_version]
    intent = model.model_validate_json(u_text(raw))
    if len(intent.player_ids) != spec.shape.population:
        raise ValueError("Configured Q/Main entrant count differs from the frozen geometry")
    return intent


def is_adoption(command):
    return command.action == "create-edition" and command.data.get("schema_version") in (
        ADOPT, ADOPT_V2, CROSS_ADOPT, PADDED_ADOPT,
    )


def _authorities(runtime, pilot, *, promotion_source=None, linked=False):
    from beta_engine.experiment_gen2 import native_auto_entry, native_entry_portfolio

    active = runtime.state.editions
    if isinstance(pilot, native_entry_portfolio.EntryPortfolio):
        return native_entry_portfolio.archived_authorities(runtime, pilot, active)
    if isinstance(pilot, native_auto_entry.AutoQMainSpec) and runtime.state.week.ordinal > pilot.week.ordinal and not any(
        row.edition.edition_id == pilot.edition_id for row in active
    ):
        outcome = native_auto_entry.draw_outcome(runtime, spec=pilot)
        if not outcome:
            raise G2IntegrityError("Automatic Entry is missing its Saved Draw outcome")
        if outcome["outcome"] == "drawn":
            historical = runtime.history_edition(pilot.edition_id)
            if historical is None:
                raise G2IntegrityError("Automatic Entry lacks its played Saved Edition")
            return (*active, historical)
    if not isinstance(pilot, (NativeQMainTwoSeason, NativeQMainPaddedPair, *QMAIN_MIXED_COMPOSITIONS)):
        if promotion_source is not None and runtime.state.week.ordinal > promotion_source[2].week.ordinal and not any(
            row.edition.edition_id == promotion_source[2].edition_id for row in active
        ):
            historical = runtime.history_edition(promotion_source[2].edition_id)
            if historical is not None and (linked or historical.draft_promotion is not None):
                return (*active, historical)
        return active
    active_ids = {authority.edition.edition_id for authority in active}
    if len(active_ids) != len(active):
        raise G2IntegrityError("Configured Q/Main source contains duplicate Editions")
    # For checked compositions, completed Editions cannot escape
    # their exact approvals at compaction.
    archived = []
    for group in pair_groups(pilot):
        for source in group.editions:
            if runtime.state.week.ordinal < group.review_week.ordinal and source.edition_id in active_ids:
                raise G2IntegrityError("Configured Q/Main authority predates its exact review week")
            if runtime.state.week.ordinal <= group.review_week.ordinal or source.edition_id in active_ids:
                continue
            authority = runtime.history_edition(source.edition_id)
            if authority is None:
                raise G2IntegrityError("Configured Q/Main source lacks a required Saved approval")
            archived.append(authority)
    return (*active, *archived)


def _portfolio_receipt_batches(runtime, authorities, pilot=None):
    """One signed schedule plus batches of at most 16 Draw receipts."""
    from beta_engine.experiment_gen2 import history_lookup, native_entry_portfolio

    schedule = None
    for start in range(0, len(authorities), 16):
        batch = authorities[start:start + 16]
        ids = tuple(dict.fromkeys(
            a.created_command_id for a in batch
            if a.canonical_binding is not None and a.canonical_binding.schema_version in NATIVE_QMAIN_BINDINGS
        ))
        receipts = {r.command_id: r for r in runtime.iter_history_receipts(ids)} if ids else {}
        for authority in batch:
            if (pilot is not None and authority.canonical_binding is None
                    and pilot.finals_for(authority.edition.edition_id) is None):
                # Exhaust the authenticated iterator before the first use.
                # All planned Editions share the same Schedule command, but
                # each still has to match its own frozen specification.
                if schedule is None:
                    db = runtime.store.db
                    position = (db.total_changes, db.execute("PRAGMA data_version").fetchone())
                    key = native_entry_portfolio.key(pilot.schedule_week, "schedule")
                    if (any(r.command_id == key for r in runtime.signed.receipts)
                            and runtime.closed["tour.receipts"].contains(runtime.sink, "cmd:" + key)):
                        raise G2IntegrityError("Duplicate historical Schedule")
                    rows = tuple(runtime.iter_history_receipts((key,)))
                    if len(rows) != 1 or rows[0].command_id != key:
                        raise G2IntegrityError("Portfolio lacks a unique signed Schedule")
                    schedule = rows[0]
                yield authority, schedule
            else:
                yield authority, receipts.get(authority.created_command_id)
        receipts.clear()
    if schedule is not None:
        history_lookup.check_history_head(runtime)
        if position != (db.total_changes, db.execute("PRAGMA data_version").fetchone()):
            raise G2ConflictError("Saved history changed during Schedule verification")


def verify_live_sources(runtime, pilot, chain):
    """Check signed bindings against the same immutable owner/package."""
    from beta_engine.experiment_gen2 import native_entry_portfolio
    from beta_engine.experiment_gen2.edition_promotion import linked_draft, source_for, verify_scheduled

    source = source_for(runtime, pilot)
    current_draft = linked_draft(runtime, source=source)
    group_evidence = {}
    portfolio_rankings = None
    # Hash the authenticated owned portfolio once per inspection. Never retain
    # this value across Saved heads or use it to bypass per-Edition checks.
    portfolio_fingerprint = pilot.fingerprint if isinstance(pilot, native_entry_portfolio.EntryPortfolio) else None
    if isinstance(pilot, native_entry_portfolio.EntryPortfolio):
        native_entry_portfolio.verify_opening_notices(runtime, pilot, portfolio_fingerprint)
        native_entry_portfolio.verify_finals_reservation_presence(
            runtime, pilot, chain, portfolio_fingerprint=portfolio_fingerprint,
        )
    authorities = _authorities(runtime, pilot, promotion_source=source, linked=current_draft is not None)
    portfolio = isinstance(pilot, native_entry_portfolio.EntryPortfolio)
    rows = (_portfolio_receipt_batches(runtime, authorities, pilot) if portfolio
            else ((authority, None) for authority in authorities))
    for authority, batch_receipt in rows:
        if (isinstance(pilot, native_entry_portfolio.EntryPortfolio)
                and pilot.finals_for(authority.edition.edition_id) is not None):
            # The presence check above authenticated this exact inert source.
            continue
        if authority.draft_promotion is not None:
            verify_scheduled(runtime, authority, source=source, current_draft=current_draft, chain=chain)
        elif current_draft is not None and current_draft.edition_id == authority.edition.edition_id:
            raise G2IntegrityError("Linked native Edition is missing its Saved scheduling proof")
        binding = authority.canonical_binding
        if binding is None or binding.schema_version not in NATIVE_QMAIN_BINDINGS:
            if isinstance(pilot, native_entry_portfolio.EntryPortfolio):
                native_entry_portfolio.verify_planned(
                    runtime, pilot, authority, batch_receipt, portfolio_fingerprint=portfolio_fingerprint,
                )
            elif isinstance(pilot, QMAIN_COMPOSITIONS):
                raise G2IntegrityError("Configured Q/Main pair contains a foreign Edition")
            continue
        spec = owned_edition(pilot, authority.edition.edition_id)
        source = next((header for revision, root, header in chain
                       if revision == binding.saved_revision_id and root == binding.saved_content_hash), None)
        if (
            spec is None
            or binding.schema_version != spec.binding_schema
            or authority.edition.edition_id != spec.edition_id
            or binding.source_event != spec.source_event()
            or binding.calendar_projection_fingerprint != spec.fingerprint
            or binding.run_package_state_fingerprint != runtime.cp.competition_root.package_fingerprint
            or binding.schedule != spec.schedule()
            or source is None
            or binding.draw_input.draw_seed != spec.seed
            or (binding.draw_input.run_id, binding.draw_input.branch_id) != (runtime.run_id, runtime.branch_id)
        ):
            raise G2IntegrityError("Synthetic Q/Main binding differs from its owned Package or Saved ancestry")

        receipt = batch_receipt
        if not portfolio:
            receipt = next(
                (item for item in runtime.state.receipts if item.command_id == authority.created_command_id),
                None,
            )
            if receipt is None:
                receipt = runtime.history_receipt(authority.created_command_id)
        if receipt is None:
            raise G2IntegrityError("Synthetic Q/Main adoption lacks its authenticated review receipt")
        request = receipt.request.get("command")
        selected = _draw_participants(binding)
        from beta_engine.experiment_gen2 import native_auto_entry

        if isinstance(spec, native_entry_portfolio.PortfolioEdition):
            if portfolio_rankings is None:
                drawn = {a.edition.edition_id for a in authorities if a.canonical_binding is not None}
                # A Draw is only compared with the week and the fingerprint of its
                # ranking. Do not hold the player lists of every past season for that.
                # Archived publications are checked against the opening notice.
                # Never ask the live history reader for a negative week.
                drawn.difference_update(
                    entry.edition_id for entry in pilot.editions
                    if isinstance(entry, native_entry_portfolio.OpeningPortfolioEdition)
                    and entry.dates()["ranking_publication_week"].ordinal < 0
                )
                portfolio_rankings = runtime.rankings_at(
                    (entry.dates()["ranking_publication_week"].ordinal
                     for entry in pilot.editions if entry.edition_id in drawn),
                    identity_only=True,
                )
            native_entry_portfolio.verify_draw(
                runtime, pilot, spec, binding, receipt, verified_rankings=portfolio_rankings,
                portfolio_fingerprint=portfolio_fingerprint,
            )
            continue
        if isinstance(spec, native_auto_entry.AutoQMainSpec):
            native_auto_entry.verify_draw_receipt(runtime, spec, binding, receipt, selected)
            continue
        try:
            intent = _read_adoption(spec, request.get("data") if isinstance(request, dict) else None)
        except ValueError as exc:
            raise G2IntegrityError("Synthetic Q/Main adoption receipt has invalid command data") from exc
        if (
            not isinstance(request, dict)
            or request.get("action") != "create-edition"
            or request.get("edition_id") is not None
            or request.get("command_id") != authority.created_command_id
            or request.get("expected_saved_head") != binding.saved_revision_id
            or receipt.request.get("explicit_confirmation") is not True
            or intent.edition_id != spec.edition_id
            or set(intent.player_ids) != selected
            or receipt.result.get("adopted_source_plan_fingerprint") != binding.source_plan_fingerprint
        ):
            raise G2IntegrityError("Synthetic Q/Main adoption receipt differs from the frozen source")
        group = pair_group_for(pilot, spec.edition_id)
        if group is not None:
            owners, bases = group_evidence.setdefault(group.review_week.ordinal, (set(), set()))
            _verify_pair_approval_source(runtime, group, authority, selected, source, owners, bases)


class NativeQMainService(CalendarTourService):
    """Derive one canonical v4 authority; all later sports use the existing slot ledger."""

    def __init__(self, runtime):
        super().__init__(None)
        self.runtime = runtime

    def _apply(self, _session, _ctx, state, authority, command, **kwargs):
        runtime = self.runtime
        pilot = runtime.native_qmain
        spec = owned_edition(pilot, command.data.get("edition_id"))
        if not is_adoption(command) or command.edition_id is not None or spec is None or authority is not None:
            raise ValueError("Synthetic Q/Main adoption requires the reviewed native Package and its exact command")
        from beta_engine.experiment_gen2.edition_promotion import reviewed_entry

        intent = _read_adoption(spec, command.data)
        scheduled = runtime.history_edition(spec.edition_id)
        promotion = reviewed_entry(runtime, spec, scheduled)
        if (
            intent.edition_id != spec.edition_id
            or state.schema_version != "calendar_tour_authority.v5"
            or runtime.pending or state != runtime.signed
            or (promotion is None and (runtime.state.week.ordinal >= spec.announcement_week.ordinal or scheduled is not None))
            or state.week.calendar != spec.week.calendar
        ):
            raise ValueError("Synthetic Q/Main must adopt its owned exact source once from a clean Saved week before announcement")

        life, _prospect = runtime._native_inputs()
        if (
            not life.policy.requires_turn_pro
            or (life.run_id, life.branch_id, life.fingerprint) != (state.run_id, state.branch_id, state.lifecycle_fingerprint)
        ):
            raise G2IntegrityError("Synthetic Q/Main requires the current owned professional lifecycle")
        owned = {player.player_id: player for player in life.players}
        sporting = {player.player_id for player in runtime.cp.players}
        players = tuple(sorted(intent.player_ids))
        group = pair_group_for(pilot, spec.edition_id)
        if group is not None:
            if state.week != group.review_week:
                raise ValueError("Configured Q/Main pair must review both Editions in the exact shared Saved week")
            group_ids = {edition.edition_id for edition in group.editions}
            reserved = {
                player for entry in runtime.signed.editions if entry.edition.edition_id in group_ids
                for player in _draw_participants(entry.canonical_binding)
            }
            if reserved.intersection(players):
                raise ValueError("Configured Q/Main pair cannot double-book a player across its two approved fields")
        if not set(players) <= (owned.keys() & sporting):
            raise ValueError("Synthetic Q/Main application contains a foreign player")
        for player in players:
            require_professional_for_entry(life, player, state.week)
            if owned[player].status != "active":
                raise ValueError("Synthetic Q/Main players must be active professionals")

        ranking = TournamentRankingSnapshotAuthority(
            schema_version="tournament_ranking_snapshot_authority.v2",
            run_id=state.run_id, branch_id=state.branch_id, event_id=spec.edition_id,
            ranking_week=state.week, ranking_snapshot=state.rankings[-1], adopted_by_command_id=command.command_id,
        )
        schedule = spec.schedule()
        applications = tuple(
            TournamentEntryApplication(
                application_id=f"{spec.edition_id}:{player}", run_id=state.run_id,
                branch_id=state.branch_id, event_id=spec.edition_id, player_id=player,
                entry_window="main", decision_slot_ordinal=schedule.qualification[0].slot if spec.cross_week else schedule.first_slot,
                nr_tie_break_token=canonical_hash({"run": state.run_id, "branch": state.branch_id, "player": player}),
            )
            for player in players
        )
        field = build_field(spec, ranking, applications)
        adopted, detail = bind_draw(runtime, spec, command, ranking, field)
        if promotion is None:
            editions = (*state.editions, adopted)
        else:
            adopted = adopted.model_copy(update={"draft_promotion": promotion})
            editions = tuple(adopted if item is scheduled else item for item in state.editions)
        return state.model_copy(update={"editions": editions}), {
            "action": command.action,
            "command_id": command.command_id,
            "manual_save_required": True,
            **detail,
        }


def entry_capacity(spec):
    shape = spec.shape
    return TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=shape.main_entrants,
        qualification_draw_size=shape.qualification_entrants,
        qualifier_spots=shape.qualifier_spots,
        wild_card_slots=getattr(spec, "wild_card_slots", 0),
    )


def build_field(spec, ranking, applications):
    return TournamentEntryFieldResolver.build_initial(
        authority=ranking, applications=applications, capacity=entry_capacity(spec),
    )


def _main_seeds(spec):
    shape = spec.shape
    rule = getattr(spec, "qualification_seed_rule", None)
    if rule is None:
        return shape.standard_main_seeds
    return rule.main_count(shape.standard_main_seeds, entrants=shape.main_entrants, wild_cards=spec.wild_card_slots)


def build_draw_inputs(spec, command_id, ranking, field, wild_card_authority=None, qualification_wild_card_authority=None):
    shape = spec.shape
    rule = getattr(spec, "qualification_seed_rule", None)
    schema = "tournament_draw_input_authority.v13" if qualification_wild_card_authority is not None else shape.draw_input_schema
    return TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id=command_id,
        draw_seed=spec.seed, schema_version=TEMPLATE_DRAW if rule is not None else schema,
        qualification_seed_rule=rule,
        main_seed_count=_main_seeds(spec), qualification_seed_count=None, wild_card_authority=wild_card_authority,
        qualification_wild_card_authority=qualification_wild_card_authority,
    )


def make_draw_source(spec, command_id, inputs, package_fingerprint):
    return FaxReferencePlayerDraw(
        schema_version=spec.source_schema, run_package_state_fingerprint=package_fingerprint,
        calendar_projection_fingerprint=spec.fingerprint, source_event=spec.source_event(), draw_input=inputs,
        draw=TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id=command_id),
    )


def bind_draw(runtime, spec, command, ranking, field, *, wild_card_authority=None,
              qualification_wild_card_authority=None, original=None):
    package = runtime.cp.competition_root.package_fingerprint
    source_id = original.draw.generated_by_command_id if original is not None else command.command_id
    inputs = build_draw_inputs(spec, source_id, ranking, field, wild_card_authority, qualification_wild_card_authority)
    source = original if original is not None else make_draw_source(spec, source_id, inputs, package)
    if (source.draw_input != inputs or source.source_event != spec.source_event()
            or source.calendar_projection_fingerprint != spec.fingerprint
            or source.run_package_state_fingerprint != package):
        raise G2IntegrityError("Original Draw differs from the owned Entry or Package")
    plan = freeze_knockout_feeder_plan(
        source=source,
        source_saved_revision_id=runtime.head_id, source_saved_content_hash=runtime.head_root,
        calendar=spec.week.calendar,
    )
    binding = NativeCanonicalDrawBinding.from_plan(plan, spec.schedule())
    adopted = edition_from_saved_plan(plan, binding, spec.week, spec.announcement_week, command.command_id)
    return adopted, {
        "adopted_source_plan_fingerprint": plan.fingerprint,
        "approved_field": field.model_dump(mode="json"),
        "draw": source.draw.model_dump(mode="json"),
    }
