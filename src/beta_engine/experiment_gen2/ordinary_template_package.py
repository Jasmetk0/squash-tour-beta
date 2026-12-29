"""Compile reviewed synthetic bindings into the existing L5 portfolio.

No draw, match, ranking or persistence logic lives here. The immutable request
and resolved payload are both covered by the Category source fingerprint.
The package still requires the normal native creation preview and confirmation.
"""
import json
from typing import Literal

from pydantic import Field, field_validator, model_validator

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.players.turn_pro_perception import SelfPerceptionPolicy
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.rankings.publication_timeline import INITIAL, RankingTimeline
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, RunPackageState, canonical_hash
from beta_engine.domain.tournaments.award_template_period import (
    AwardTemplatePeriod, resolve_award_period, validate_award_periods,
)
from beta_engine.domain.tournaments.configured_qmain import GeneralConfiguredQMainGeometry
from beta_engine.domain.tournaments.draw_input_authority import (
    MainSeedBinding, QualificationFillPolicy, QualificationSeedRule,
)
from beta_engine.domain.tournaments.entry_ranking_template import EntryRankingTemplate
from beta_engine.domain.tournaments.entry_timing_template import resolve_announced_live_entry
from beta_engine.domain.tournaments.phase_rankings import PhaseRankingTemplate
from beta_engine.experiment_gen2.native_phase_rankings import resolve_phase_dates
from beta_engine.domain.tournaments.main_reservation_offer import MainReservationOffer, reservation_scope
from beta_engine.domain.tournaments.main_reservation_release import MainReservationRelease
from beta_engine.domain.tournaments.ordinary_opening_notice import OpeningNoticeSource
from beta_engine.domain.tournaments.ordinary_edition_template import (
    OrdinaryEditionTemplateBinding,
    OrdinaryEditionTemplateComponents,
    OrdinaryEditionTemplateProjection,
    ScheduledEditionInput,
    project_scheduled_ordinary_edition,
)
from beta_engine.experiment_gen2.native_entry_declines import MainCloseDeclines
from beta_engine.experiment_gen2.native_joint_entry import JointEntryChoice
from beta_engine.experiment_gen2.native_entry_portfolio import (
    CONCRETE_AVAILABILITY, GENERAL_KIND, OPENING_KIND, OpeningPortfolioEdition, REVIEWED_Q_WC_KIND, REVIEWED_WC_KIND, SCOPE,
    EntryPortfolio, GeneralSchedulePortfolioEdition, ReviewedMainWildCardPortfolioEdition,
    ReviewedQualificationWildCardPortfolioEdition, SEEDED_KIND, TemplateSeedPortfolioEdition,
    SEEDED_OPENING_KIND, SeededOpeningPortfolioEdition, PHASE_KIND, PhasePortfolioEdition,
    SEEDED_PHASE_KIND, SeededPhasePortfolioEdition, RESERVED_PHASE_KIND, ReservedPhasePortfolioEdition,
)
from beta_engine.experiment_gen2.native_commitment_review import ReviewedTransfer
from beta_engine.experiment_gen2.native_finals_reservation import CHRONOLOGICAL_ORDER, KIND as FINALS_KIND
from beta_engine.experiment_gen2.native_finals_reservation import NativeFinalsReservation
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    PositionalWildCardReview, ReviewedInitialMainWildCards, ReviewedInitialQualificationWildCards,
    ReviewedInitialWildCardFieldPositionsV2,
)


class NativeEditionProfile(FrozenInput):
    """Explicit additional native policy, never inferred from an ATP category."""

    name: str = Field(min_length=1, max_length=160)
    qualification_fill_policy: QualificationFillPolicy | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )
    joint_entry: JointEntryChoice | None = Field(default=None, exclude_if=lambda value: value is None)
    main_close_declines: MainCloseDeclines | None = Field(default=None, exclude_if=lambda value: value is None)
    result_validity_weeks: int | None = Field(default=None, ge=1, exclude_if=lambda v: v is None)
    seed: int = Field(ge=0, le=2**63 - 1)
    host_country: str = Field(pattern=r"^[A-Z]{3}$")
    region: str = Field(min_length=1, max_length=80)
    site_id: str = Field(min_length=1, max_length=120)
    decision_slots_per_week: int = Field(ge=1, le=8)
    tuning: EntryTuningConfig
    perception: SelfPerceptionPolicy


class NativeNominationReview(FrozenInput):
    """The native WC models own candidate order, availability and reserves."""

    main: ReviewedInitialMainWildCards | PositionalWildCardReview | None = None
    qualification: ReviewedInitialQualificationWildCards | PositionalWildCardReview | None = None

    @field_validator("main", "qualification")
    @classmethod
    def require_explicit_reserve_policy(cls, value):
        # A stray count in a legacy document must never relax strict v1 reserves.
        if isinstance(value, ReviewedInitialWildCardFieldPositionsV2) and "schema_version" not in value.model_fields_set:
            raise ValueError("NATIVE_WC_RESERVE_POLICY_REQUIRED")
        return value

    @property
    def bounded_reserves(self):
        return any(isinstance(lane, ReviewedInitialWildCardFieldPositionsV2)
                   for lane in (self.main, self.qualification))


class NativeTemplateInput(FrozenInput):
    binding: OrdinaryEditionTemplateBinding
    components: OrdinaryEditionTemplateComponents
    source: ScheduledEditionInput
    profile: NativeEditionProfile
    award_category_id: str | None = Field(default=None, min_length=1, exclude_if=lambda v: v is None)
    main_release: MainReservationRelease | None = Field(default=None, exclude_if=lambda v: v is None)
    main_offer: MainReservationOffer | None = Field(default=None, exclude_if=lambda v: v is None)
    nominations: NativeNominationReview | None = Field(default=None, exclude_if=lambda v: v is None)
    reviewed_transfers: tuple[ReviewedTransfer, ...] = Field(default=(), exclude_if=lambda value: not value)
    phase_policy: PhaseRankingTemplate | None = Field(default=None, exclude_if=lambda v: v is None)
    opening_notice: OpeningNoticeSource | None = Field(default=None, exclude_if=lambda v: v is None)

    @property
    def notice_target(self):
        return canonical_hash(self.model_dump(mode="json", exclude={"opening_notice"}))

    def _require_phase_nominations(self):
        if self.opening_notice:
            raise NativeTemplateUnsupported("PHASE_RANKING_DIRECT_ONLY")
        if not self.phase_policy.requires_reviewed_places:
            if self.nominations:
                raise NativeTemplateUnsupported("PHASE_RANKING_DIRECT_ONLY")
            return
        self._require_reviewed_phase_places()

    def _require_reviewed_phase_places(self) -> None:
        review = self.nominations
        if not review or not any((review.main, review.qualification)):
            raise NativeTemplateUnsupported("PHASE_RANKING_NOMINATIONS_REQUIRED")
        if self.components.format_template.qualification_seed_policy != "template-count.v2":
            raise NativeTemplateUnsupported("PHASE_RANKING_SEED_RULE_REQUIRED")

    def resolve_live_dates(self, projection):
        source = self.opening_notice
        if self.phase_policy is not None:
            self._require_phase_nominations()
            return resolve_phase_dates(self.phase_policy, projection)
        if source is None:
            return projection.initial_timing, projection.ranking_publication_week
        if source.event_id != self.source.edition_id or source.selection_fingerprint != self.notice_target:
            raise ValueError("OPENING_NOTICE_SELECTION_MISMATCH")
        return resolve_announced_live_entry(projection, source.timing, archived_main=bool(source.archived_main))


class NativeTemplatePackage(FrozenInput):
    schema_version: Literal["synthetic_ordinary_package.v1", "synthetic_ordinary_with_finals_package.v1",
                            "synthetic_ordinary_chronological_package.v1"] = (
        "synthetic_ordinary_package.v1"
    )
    package_id: str = Field(pattern=r"^synthetic-[a-z0-9][a-z0-9-]{0,62}$")
    revision: int = Field(ge=1)
    calendar: RunCalendar
    editions: tuple[NativeTemplateInput, ...] = Field(min_length=1)
    ranking_timeline: RankingTimeline | None = Field(default=None, exclude_if=lambda v: v is None)
    entry_ranking: EntryRankingTemplate | None = Field(default=None, exclude_if=lambda v: v is None)
    award_periods: tuple[AwardTemplatePeriod, ...] = Field(default=(), exclude_if=lambda v: not v)
    finals: tuple[NativeFinalsReservation, ...] = Field(default=(), exclude_if=lambda v: not v)
    availability_policy: Literal["concrete-same-venue-slots.v1"] | None = Field(
        default=None, exclude_if=lambda v: v is None,
    )

    @model_validator(mode="after")
    def check_award_scope(self):
        if self.ranking_timeline:
            self.ranking_timeline.require_clock(self.calendar)
        validate_award_periods(self.award_periods, self.calendar)
        for item in self.editions:
            if bool(self.award_periods) != (item.award_category_id is not None):
                raise ValueError("AWARD_PERIOD_CATEGORY_REQUIRED")
            if self.award_periods and self.period_for(item).award != item.components.award_template:
                raise ValueError("AWARD_PERIOD_PIN_MISMATCH")
        return self

    def publication_for(self, item):
        projection = project_scheduled_ordinary_edition(
            binding=item.binding, components=item.components, source=item.source, runtime_calendar=self.calendar,
        )
        return item.resolve_live_dates(projection.timing_projection)[1]

    @property
    def portfolio_order_policy(self):
        if self.schema_version == "synthetic_ordinary_chronological_package.v1":
            return CHRONOLOGICAL_ORDER
        return None

    def period_for(self, item):
        return resolve_award_period(
            self.award_periods, category_id=item.award_category_id,
            format_fingerprint=item.components.format_template.fingerprint, schedule=item.source.schedule,
        )

    @model_validator(mode="after")
    def check_finals_schema(self):
        if bool(self.finals) != (self.schema_version == "synthetic_ordinary_with_finals_package.v1"):
            raise ValueError("NATIVE_FINALS_PACKAGE_SCHEMA_MISMATCH")
        return self


OPENING_SCHEDULE_REQUIRED = "NATIVE_OPENING_WEEK_ANNOUNCEMENT_REQUIRES_SCHEDULE"


class NativeTemplateUnsupported(ValueError):
    """Known capability or review gap in an otherwise authored selection."""

    def __init__(
        self, message: str, *, blockers: tuple[str, ...] = (), prestart_positions: tuple[str, ...] = (),
    ):
        super().__init__(message)
        self.blockers = blockers or (message,)
        self.prestart_positions = prestart_positions


class NativeEditionCompatibility(FrozenInput):
    """Per-edition compiler result for one exact authored selection."""

    edition_id: str
    selection_fingerprint: str
    resolved_kind: str | None = None
    resolved_fingerprint: str | None = None
    blockers: tuple[str, ...] = ()
    prestart_positions: tuple[str, ...] = ()


def _position(clock: RunCalendar, ordinal: int) -> RunWeekPosition:
    position = clock.position_at_ordinal(ordinal)
    return RunWeekPosition(
        calendar=clock, season_index=position.season_index, week=position.season_week,
    )


def _check_quota(count, review, error):
    if count != (len(review.nominees) if review else 0):
        raise NativeTemplateUnsupported(error)


def _reviewed_nomination_blockers(fmt, review, opening):
    if not fmt.qualification_sections:
        raise NativeTemplateUnsupported("NATIVE_Q_REQUIRED")
    main = review and review.main
    qualification = review and review.qualification
    _check_quota(fmt.main_wild_cards, main, "NATIVE_MAIN_WC_REVIEW_REQUIRED")
    _check_quota(fmt.qualification_wild_cards, qualification, "NATIVE_Q_WC_REVIEW_REQUIRED")
    # Only the existing v7 authority can satisfy this single projection blocker.
    # It independently validates binary sections. Preserve every other refusal.
    covered = {"format:Q_WILD_CARD_AUTHORITY_REQUIRED"} if qualification else set()
    if fmt.qualification_seed_policy == "template-count.v2":
        covered.add("format:Q_SEED_POLICY_RUNTIME_REQUIRED")
    if fmt.main_seed_policy is not None:
        covered.add("format:MAIN_SEED_POLICY_RUNTIME_REQUIRED")
    if opening:
        covered.add("timing:PRESTART_BINDING_REQUIRED")
    return covered


def _require_main_release_scope(release: MainReservationRelease, shape, item: NativeTemplateInput) -> None:
    other_authorities = (item.nominations, item.opening_notice, item.phase_policy)
    if release.shape != shape or any(source is not None for source in other_authorities):
        raise NativeTemplateUnsupported("NATIVE_MAIN_RELEASE_SCOPE")
    if release.template.qualification_seed_policy != "master-classic.v1":
        raise NativeTemplateUnsupported("NATIVE_MAIN_RELEASE_SCOPE")


def _check_nominations(projection: OrdinaryEditionTemplateProjection, item: NativeTemplateInput, release) -> None:
    opening = item.opening_notice is not None
    phase = item.phase_policy is not None
    review = item.nominations
    fmt = projection.format_projection.template
    covered = _reviewed_nomination_blockers(fmt, review, opening)
    # Only the existing reviewed Q-WC edition (v7) owns this opt-in policy
    # in the ordinary compiler. Never downgrade another seed or timing rule.
    if review and review.bounded_reserves and (
        not review.qualification or opening or phase or fmt.qualification_seed_policy != "master-classic.v1"
    ):
        raise NativeTemplateUnsupported("NATIVE_WC_RESERVES_V2_REQUIRE_REVIEWED_V7")
    if phase:
        covered.add("timing:SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY")
    if release is not None:
        _require_main_release_scope(release, projection.format_projection, item)
        covered.add("format:OTHER_MAIN_RESERVATION_AUTHORITY_REQUIRED")
    remaining = [code for code in projection.component_blockers if code not in covered]
    if remaining:
        ordinals = projection.timing_projection.nominal_ordinals.model_dump()
        raise NativeTemplateUnsupported(
            "NATIVE_COMPONENT_BLOCKED " + ", ".join(remaining),
            blockers=tuple(remaining),
            prestart_positions=tuple(sorted(name for name, ordinal in ordinals.items() if ordinal < 0)),
        )


def _require_supported(projection: OrdinaryEditionTemplateProjection) -> None:
    if projection.award_projection.template.ranking_status != "ranked":
        raise NativeTemplateUnsupported("NATIVE_RANKED_REQUIRED")
    dates = projection.timing_projection.nominal_ordinals
    # The Portfolio schedules at least one transition before public notice.
    # W1 has no negative Entry positions but still lacks that transition.
    if dates.announcement == 0:
        raise NativeTemplateUnsupported(OPENING_SCHEDULE_REQUIRED)
    if dates.first_operation != dates.main_open:
        raise NativeTemplateUnsupported("NATIVE_PRIOR_OPERATION_UNSUPPORTED")
    if dates.final_commitment != dates.qualification_close:
        raise NativeTemplateUnsupported("NATIVE_COMMITMENT_AT_Q_CLOSE_REQUIRED")


def _geometry(projection: OrdinaryEditionTemplateProjection) -> GeneralConfiguredQMainGeometry:
    fmt = projection.format_projection.template
    return GeneralConfiguredQMainGeometry(
        main_entrants=fmt.main_entrants,
        qualification_entrants=sum(fmt.qualification_sections),
        qualifier_spots=len(fmt.qualification_sections),
        main_seed_count=None if fmt.main_seed_policy else fmt.main_seeds,
    )


def _seeded_spec(review, fmt, opening, fields):
    fill = fields.pop("qualification_fill_policy", None)
    model, kind = TemplateSeedPortfolioEdition, SEEDED_KIND
    if "phase_policy" in fields:
        if fields["phase_policy"].requires_reviewed_places:
            model, kind = ReservedPhasePortfolioEdition, RESERVED_PHASE_KIND
        else:
            model, kind = SeededPhasePortfolioEdition, SEEDED_PHASE_KIND
    elif opening is not None:
        model, kind = SeededOpeningPortfolioEdition, SEEDED_OPENING_KIND
        fields["opening_notice"] = opening
    return model(
        schema_version=kind, **fields,
        reviewed_initial_main_wild_cards=review.main if review else None,
        reviewed_initial_qualification_wild_cards=review.qualification if review else None,
        qualification_seed_rule=QualificationSeedRule(
            policy=fmt.qualification_seed_policy, edition_id=fields["edition_id"], qualification_fill_policy=fill,
            template_id=fmt.template_id, revision=fmt.revision, format_fingerprint=fmt.fingerprint,
            seed_count=fmt.qualification_seeds, wild_cards=fmt.qualification_wild_cards,
            main_binding=MainSeedBinding(
                policy=fmt.main_seed_policy, edition_id=fields["edition_id"], format_json=fmt.model_dump_json(),
            ) if fmt.main_seed_policy else None,
        ),
    )


def _native_spec(review: NativeNominationReview | None, fmt, *, opening=None, **fields) -> GeneralSchedulePortfolioEdition:
    if fmt.qualification_seed_policy == "template-count.v2":
        return _seeded_spec(review, fmt, opening, fields)
    if fields.get("qualification_fill_policy"):
        raise NativeTemplateUnsupported("Q_BYES_TEMPLATE_SEED_RULE_REQUIRED")
    if "phase_policy" in fields:
        return PhasePortfolioEdition(schema_version=PHASE_KIND, **fields)
    if opening is not None:
        if review:
            raise NativeTemplateUnsupported("OPENING_DIRECT_FORMAT_REQUIRED")
        return OpeningPortfolioEdition(schema_version=OPENING_KIND, opening_notice=opening, **fields)
    if review is None:
        return GeneralSchedulePortfolioEdition(schema_version=GENERAL_KIND, **fields)
    if review.qualification is not None:
        return ReviewedQualificationWildCardPortfolioEdition(
            schema_version=REVIEWED_Q_WC_KIND, **fields,
            reviewed_initial_main_wild_cards=review.main,
            reviewed_initial_qualification_wild_cards=review.qualification,
        )
    if not isinstance(review.main, ReviewedInitialMainWildCards):
        raise NativeTemplateUnsupported("NATIVE_MAIN_ONLY_NEEDS_IDENTITY_REVIEW")
    return ReviewedMainWildCardPortfolioEdition(
        schema_version=REVIEWED_WC_KIND, **fields,
        reviewed_initial_main_wild_cards=review.main,
    )


def _check_entry_ranking(template, publication, timeline):
    # Capability guard for the configured native creation path. This does
    # not install a policy. The signed publication is checked again on read.
    try:
        selected = template.at_publication(publication)
    except ValueError as exc:
        raise NativeTemplateUnsupported(str(exc)) from exc
    if selected.policy != (timeline.at(publication) if timeline else INITIAL):
        raise NativeTemplateUnsupported("ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED")


def _check_publication(item, request, publication):
    opening = item.opening_notice
    if opening is None or opening.prior is None:
        if request.entry_ranking is not None:
            _check_entry_ranking(request.entry_ranking, publication, request.ranking_timeline)
        return
    opening.resolved_dates(item.source.schedule.qualification[0].week)
    if request.entry_ranking is None:
        raise NativeTemplateUnsupported("ENTRY_HISTORICAL_POLICY_REQUIRED")
    request.entry_ranking.require_publication(publication, opening.prior.policy)


def _phase_fields(policy, timing, request):
    if policy is None:
        return {}
    if request.entry_ranking is not None:
        play = timing.first_play.ordinal
        dates = (timing.nominal_ordinals.qualification_ranking_publication,
                 play - policy.main_seed_before_play_weeks, play - policy.qualification_seed_before_play_weeks)
        for day in dates:
            _check_entry_ranking(request.entry_ranking, _position(request.calendar, day), request.ranking_timeline)
    return {"phase_policy": policy, "phase_timing": timing}


def _compile_edition(item: NativeTemplateInput, request: NativeTemplatePackage) -> GeneralSchedulePortfolioEdition:
    clock = request.calendar
    plan = item.source.schedule
    # Creating a new career needs exact calendar equality. Later horizon
    # extension is checked at read time by the existing schedule authority.
    if plan.calendar != clock:
        raise ValueError("NATIVE_CREATION_CLOCK_MISMATCH")
    projection = project_scheduled_ordinary_edition(
        binding=item.binding, components=item.components,
        source=item.source, runtime_calendar=clock,
    )
    opening = item.opening_notice
    initial, publication = item.resolve_live_dates(projection.timing_projection)
    scope = reservation_scope(item)
    _check_nominations(projection, item, scope)
    if scope is not None and request.availability_policy != CONCRETE_AVAILABILITY:
        raise NativeTemplateUnsupported("NATIVE_MAIN_RELEASE_CUTOFF_POLICY")
    _require_supported(projection)
    timing = projection.timing_projection
    points = projection.award_projection.canonical_point_distribution
    if not points or initial is None:
        raise ValueError("NATIVE_PROJECTION_INCOMPLETE")
    _check_publication(item, request, publication)
    phase_fields = _phase_fields(item.phase_policy, timing, request)
    return _native_spec(
        item.nominations, projection.format_projection.template, edition_id=item.source.edition_id,
        availability_policy=request.availability_policy, reviewed_transfers=item.reviewed_transfers,
        **item.profile.model_dump(mode="python", round_trip=True, exclude={"tuning", "perception"}),
        tuning=item.profile.tuning, perception=item.profile.perception,
        geometry=_geometry(projection), round_schedule=plan,
        main_release=item.main_release, main_offer=item.main_offer,
        portfolio_order_policy=request.portfolio_order_policy,
        qualification_slots=tuple(p.slot for p in plan.qualification),
        main_slots=tuple(p.slot for p in plan.main),
        week=plan.main[-1].week,
        opening=opening, **phase_fields,
        announcement_week=opening.timing.announcement if opening else _position(clock, timing.nominal_ordinals.announcement),
        draw_week=opening.timing.draw if opening else _position(clock, timing.nominal_ordinals.draw),
        entry_timing=initial,
        point_table={row.stage: row.points for row in points},
    )


def _entity(spec: GeneralSchedulePortfolioEdition | NativeFinalsReservation) -> PackageEntity:
    versions = {GENERAL_KIND: 5, REVIEWED_WC_KIND: 6, REVIEWED_Q_WC_KIND: 7, SEEDED_KIND: 9,
                OPENING_KIND: 10, SEEDED_OPENING_KIND: 11, PHASE_KIND: 12,
                SEEDED_PHASE_KIND: 13, RESERVED_PHASE_KIND: 14, FINALS_KIND: 1}
    return PackageEntity(
        source_entity_id=spec.edition_id, entity_kind=spec.schema_version,
        entity_schema_version=versions[spec.schema_version], scope=SCOPE,
        payload=spec.model_dump(mode="json"),
    )


def _selected_components(edition):
    parts = edition.components
    yield from (parts.format_template, parts.award_template, parts.timing_template)
    if edition.phase_policy is not None:
        yield edition.phase_policy
    scope = reservation_scope(edition)
    if scope is not None:
        yield scope.policy


def _component_key(component):
    return component.schema_version, component.template_id, component.revision


def _pin_component(pinned, component):
    key = _component_key(component)
    fingerprint = component.fingerprint
    if pinned.setdefault(key, fingerprint) != fingerprint:
        raise ValueError(f"NATIVE_COMPONENT_REVISION_CONFLICT {key}")


def reviewed_revision_fingerprint(request: NativeTemplatePackage, proposed) -> str:
    """Apply the compiler's revision rule to a proposal without adopting it."""
    key = _component_key(proposed)
    fingerprint = proposed.fingerprint
    pinned = {key: fingerprint}
    for edition in request.editions:
        for component in _selected_components(edition):
            if _component_key(component) == key:
                _pin_component(pinned, component)
    return fingerprint


def _check_component_revisions(editions: tuple[NativeTemplateInput, ...]) -> None:
    """One definition per component type, ID and revision across the whole selection."""
    pinned = {}
    for edition in editions:
        for component in _selected_components(edition):
            _pin_component(pinned, component)


def inspect_native_ordinary_editions(request: NativeTemplatePackage) -> tuple[NativeEditionCompatibility, ...]:
    """Collect known compiler blockers without selecting a partial package.

    Each result uses the native compiler and retains its first refusal.
    Malformed one-edition sources still fail closed. Final portfolio validation, approval, rights and actual
    career execution remain separate from this report.
    """
    checked = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    if checked.finals:
        raise ValueError("NATIVE_ORDINARY_COMPATIBILITY_REQUIRES_ORDINARY_ONLY")
    if len({item.source.edition_id for item in checked.editions}) != len(checked.editions):
        raise ValueError("NATIVE_COMPATIBILITY_DUPLICATE_EDITION")
    _check_component_revisions(checked.editions)
    result = []
    for item in checked.editions:
        selection = {
            "edition_id": item.source.edition_id,
            "selection_fingerprint": canonical_hash({
                "selection": item.model_dump(mode="json"), "availability_policy": checked.availability_policy,
                **({"portfolio_order_policy": checked.portfolio_order_policy} if checked.portfolio_order_policy else {}),
                **({"ranking_timeline": checked.ranking_timeline.model_dump(mode="json")} if checked.ranking_timeline else {}),
                **({"entry_ranking": checked.entry_ranking.model_dump(mode="json")} if checked.entry_ranking else {}),
                **({"award_period": checked.period_for(item).model_dump(mode="json")} if checked.award_periods else {}),
            }),
        }
        try:
            resolved = _compile_edition(item, checked)
        except NativeTemplateUnsupported as error:
            result.append(NativeEditionCompatibility(
                **selection, blockers=error.blockers, prestart_positions=error.prestart_positions,
            ))
        else:
            result.append(NativeEditionCompatibility(
                **selection, resolved_kind=resolved.schema_version, resolved_fingerprint=resolved.fingerprint,
            ))
    return tuple(result)


def compile_native_template_package(request: NativeTemplatePackage) -> CanonicalPackageDocument:
    """Return a fresh canonical input without resolving players or writing a Run."""
    checked = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    _check_component_revisions(checked.editions)
    specs = tuple(_compile_edition(row, checked) for row in checked.editions)
    # The portfolio rejects duplicate/unordered IDs and incompatible policies.
    if len(checked.finals) == 1:
        portfolio = EntryPortfolio(editions=specs, finals=checked.finals[0])
    else:
        portfolio = EntryPortfolio(editions=specs, finals_reservations=checked.finals)
    owned = (*portfolio.editions, *portfolio.all_finals)
    return CanonicalPackageDocument(
        package_type="Category", package_id=checked.package_id,
        source_version=checked.revision, explicit_scope=(SCOPE,),
        provenance={"synthetic_ordinary_input": checked.model_dump(mode="json")},
        entities=tuple(_entity(spec) for spec in sorted(owned, key=lambda spec: spec.edition_id)),
    )


def check_opening_document(document: CanonicalPackageDocument) -> None:
    """Check internal consistency at Preview. Independent approval still needs the external selection."""
    raw = (document.provenance or {}).get("synthetic_ordinary_input")
    if not isinstance(raw, dict):
        raise ValueError("OPENING_PACKAGE_SELECTION_REQUIRED")
    selection = NativeTemplatePackage.model_validate_json(json.dumps(raw))
    verify_native_template_package(selection, document)


def verify_native_template_package(
    request: NativeTemplatePackage, document: CanonicalPackageDocument,
) -> CanonicalPackageDocument:
    """Compare with an independently supplied selection before native preview.

    Provenance in the candidate itself is never trusted as the selection.
    Return a fresh compilation to avoid retaining mutable nested dictionaries.
    """
    trusted = compile_native_template_package(request)
    if document.source_fingerprint != trusted.source_fingerprint:
        raise ValueError("NATIVE_TEMPLATE_PACKAGE_MISMATCH")
    return trusted


def verify_saved_template_selection(request: NativeTemplatePackage, saved: RunPackageState) -> None:
    """Check the selected Category in a loaded, authenticated native snapshot.

    Local entity numbers are allocated after the World by the Run. Compare
    the immutable package version and its content independently of that offset.
    Native loading remains responsible for branch ownership and history.
    """
    trusted = compile_native_template_package(request)
    expected = snapshot_new_run_packages((trusted,), saved.run_id, saved.branch_id)
    versions = tuple(v for v in saved.package_versions if v.package_id == trusted.package_id)
    if len(versions) != 1 or canonical_hash(versions[0].model_dump(mode="json")) != canonical_hash(
        expected.package_versions[0].model_dump(mode="json")
    ):
        raise ValueError("SAVED_TEMPLATE_VERSION_MISMATCH")
    actual = [row for row in saved.entities if row.source_package_id == trusted.package_id]
    if len(actual) != len(expected.entities):
        raise ValueError("SAVED_TEMPLATE_ROSTER_MISMATCH")
    for row, original in zip(actual, expected.entities, strict=True):
        local = original.model_copy(update={"run_local_id": row.run_local_id})
        if row != local or row.content_fingerprint != original.content_fingerprint:
            raise ValueError("SAVED_TEMPLATE_ENTITY_MISMATCH")
