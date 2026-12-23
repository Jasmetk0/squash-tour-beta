"""Compile reviewed synthetic ordinary bindings into the existing L5 portfolio.

No draw, match, ranking or persistence logic lives here. The immutable request
and resolved payload are both covered by the Category source fingerprint.
The package still requires the normal native creation preview and confirmation.
"""
from typing import Literal

from pydantic import Field

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.players.turn_pro_perception import SelfPerceptionPolicy
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageEntity, RunPackageState, canonical_hash
from beta_engine.domain.tournaments.configured_qmain import GeneralConfiguredQMainGeometry
from beta_engine.domain.tournaments.ordinary_edition_template import (
    OrdinaryEditionTemplateBinding,
    OrdinaryEditionTemplateComponents,
    OrdinaryEditionTemplateProjection,
    ScheduledEditionInput,
    project_scheduled_ordinary_edition,
)
from beta_engine.experiment_gen2.native_entry_portfolio import (
    GENERAL_KIND, SCOPE, EntryPortfolio, GeneralSchedulePortfolioEdition,
)


class NativeEditionProfile(FrozenInput):
    """Explicit additional native policy, never inferred from an ATP category."""

    name: str = Field(min_length=1, max_length=160)
    seed: int = Field(ge=0, le=2**63 - 1)
    host_country: str = Field(pattern=r"^[A-Z]{3}$")
    region: str = Field(min_length=1, max_length=80)
    site_id: str = Field(min_length=1, max_length=120)
    decision_slots_per_week: int = Field(ge=1, le=8)
    tuning: EntryTuningConfig
    perception: SelfPerceptionPolicy


class NativeTemplateInput(FrozenInput):
    binding: OrdinaryEditionTemplateBinding
    components: OrdinaryEditionTemplateComponents
    source: ScheduledEditionInput
    profile: NativeEditionProfile


class NativeTemplatePackage(FrozenInput):
    schema_version: Literal["synthetic_ordinary_package.v1"] = "synthetic_ordinary_package.v1"
    package_id: str = Field(pattern=r"^synthetic-[a-z0-9][a-z0-9-]{0,62}$")
    revision: int = Field(ge=1)
    calendar: RunCalendar
    editions: tuple[NativeTemplateInput, ...] = Field(min_length=1)


def _position(clock: RunCalendar, ordinal: int) -> RunWeekPosition:
    position = clock.position_at_ordinal(ordinal)
    return RunWeekPosition(
        calendar=clock, season_index=position.season_index, week=position.season_week,
    )


def _require_supported(projection: OrdinaryEditionTemplateProjection) -> None:
    if projection.component_blockers:
        raise ValueError("NATIVE_COMPONENT_BLOCKED " + ", ".join(projection.component_blockers))
    fmt = projection.format_projection.template
    if not fmt.qualification_sections:
        raise ValueError("NATIVE_Q_REQUIRED")
    if fmt.main_wild_cards:
        raise ValueError("NATIVE_MAIN_WC_REVIEW_REQUIRED")
    if projection.award_projection.template.ranking_status != "ranked":
        raise ValueError("NATIVE_RANKED_REQUIRED")
    dates = projection.timing_projection.nominal_ordinals
    if dates.first_operation != dates.main_open:
        raise ValueError("NATIVE_PRIOR_OPERATION_UNSUPPORTED")
    if dates.final_commitment != dates.qualification_close:
        raise ValueError("NATIVE_COMMITMENT_AT_Q_CLOSE_REQUIRED")


def _geometry(projection: OrdinaryEditionTemplateProjection) -> GeneralConfiguredQMainGeometry:
    fmt = projection.format_projection.template
    return GeneralConfiguredQMainGeometry(
        main_entrants=fmt.main_entrants,
        qualification_entrants=sum(fmt.qualification_sections),
        qualifier_spots=len(fmt.qualification_sections),
        main_seed_count=fmt.main_seeds,
    )


def _compile_edition(item: NativeTemplateInput, clock: RunCalendar) -> GeneralSchedulePortfolioEdition:
    plan = item.source.schedule
    # Creating a new career needs exact calendar equality. Later horizon
    # extension is checked at read time by the existing schedule authority.
    if plan.calendar != clock:
        raise ValueError("NATIVE_CREATION_CLOCK_MISMATCH")
    projection = project_scheduled_ordinary_edition(
        binding=item.binding, components=item.components,
        source=item.source, runtime_calendar=clock,
    )
    _require_supported(projection)
    timing = projection.timing_projection
    points = projection.award_projection.canonical_point_distribution
    if not points or timing.initial_timing is None:
        raise ValueError("NATIVE_PROJECTION_INCOMPLETE")
    return GeneralSchedulePortfolioEdition(
        schema_version=GENERAL_KIND, edition_id=item.source.edition_id,
        **item.profile.model_dump(mode="python", round_trip=True, exclude={"tuning", "perception"}),
        tuning=item.profile.tuning, perception=item.profile.perception,
        geometry=_geometry(projection), round_schedule=plan,
        qualification_slots=tuple(p.slot for p in plan.qualification),
        main_slots=tuple(p.slot for p in plan.main),
        week=plan.main[-1].week,
        announcement_week=_position(clock, timing.nominal_ordinals.announcement),
        draw_week=_position(clock, timing.nominal_ordinals.draw),
        entry_timing=timing.initial_timing,
        point_table={row.stage: row.points for row in points},
    )


def _entity(spec: GeneralSchedulePortfolioEdition) -> PackageEntity:
    return PackageEntity(
        source_entity_id=spec.edition_id, entity_kind=GENERAL_KIND,
        entity_schema_version=5, scope=SCOPE, payload=spec.model_dump(mode="json"),
    )


def _check_component_revisions(editions: tuple[NativeTemplateInput, ...]) -> None:
    """One definition per component type, ID and revision across the whole selection."""
    pinned = {}
    for edition in editions:
        parts = edition.components
        for component in (parts.format_template, parts.award_template, parts.timing_template):
            key = (component.schema_version, component.template_id, component.revision)
            fingerprint = component.fingerprint
            if pinned.setdefault(key, fingerprint) != fingerprint:
                raise ValueError(f"NATIVE_COMPONENT_REVISION_CONFLICT {key}")


def compile_native_template_package(request: NativeTemplatePackage) -> CanonicalPackageDocument:
    """Return a fresh canonical input without resolving players or writing a Run."""
    checked = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    _check_component_revisions(checked.editions)
    specs = tuple(_compile_edition(row, checked.calendar) for row in checked.editions)
    # The portfolio rejects duplicate/unordered IDs and incompatible policies.
    portfolio = EntryPortfolio(editions=specs)
    return CanonicalPackageDocument(
        package_type="Category", package_id=checked.package_id,
        source_version=checked.revision, explicit_scope=(SCOPE,),
        provenance={"synthetic_ordinary_input": checked.model_dump(mode="json")},
        entities=tuple(_entity(spec) for spec in portfolio.editions),
    )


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
