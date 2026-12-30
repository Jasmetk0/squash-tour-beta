"""Direct creation of a configured, unplayed custom Tour in an independent L5 file."""

import os
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from tempfile import TemporaryDirectory
from pydantic import Field, model_validator

from beta_engine.core.sport_arithmetic import Numerics, selected
from beta_engine.application.calendar_initial_world import (
    CalendarInitialWorldState,
    build_calendar_initial_population,
    derive_calendar_bootstrap_lifecycle,
)
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
    RunCalendarInitialPoolPreviewService,
)
from beta_engine.application.world_package_registry_service import (
    WorldPackageRegistryService,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.players.calendar_sporting_week import LogicalWeeklyRng
from beta_engine.domain.players.sport_rng_v3 import selected_stream
from beta_engine.domain.tournaments.entry_portfolio import EntryResultFormat
from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthState,
    build_fresh_calendar_health,
)
from beta_engine.domain.players.calendar_lifecycle import CalendarPlayerLifecycleState
from beta_engine.domain.players.calendar_opening_intake import CalendarOpeningIntakeState, admit_opening
from beta_engine.domain.players.calendar_prospect_birth import birth_sporting_records
from beta_engine.domain.players.fax_sporting_root import NativeSportingRoot
from beta_engine.domain.players.lifecycle import PlayerLifecyclePolicy
from beta_engine.domain.players.sporting import PlayerSportingBootstrapPolicy
from beta_engine.domain.players.sporting_bootstrap import derive_bootstrap_record
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_containers import (
    INITIAL_BRANCH_DISPLAY_NAME,
    WORKING_RUN_STATUS,
    normalize_run_display_name,
)
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageType,
    canonical_hash,
)
from beta_engine.domain.run_revisions import initial_saved_revision_payload
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint,
    GlobalTourState,
    upgrade,
)
from beta_engine.domain.tournaments.calendar_tour import CalendarTourEdition
from beta_engine.domain.tournaments.calendar_tour_bootstrap import initial_tour
from beta_engine.experiment_gen2 import (
    native_auto_entry,
    native_entry_portfolio,
    native_fax_v03_reference,
    native_qmain,
    verified_heads,
)
from beta_engine.experiment_gen2.l5store import COMPACT_SNAPSHOT_BASE, NATIVE_CREATION, NATIVE_SCHEMA, L5Store
from beta_engine.experiment_gen2 import native_finals_reservation
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.world_packages import OFFICIAL_FAX_WORLD_ID

EDITION_KIND = "calendar_tournament_edition.v2"
EDITION_SCOPE = "native_tour_edition"
EDITION_SCOPES = (
    (EDITION_SCOPE,), (native_qmain.SCOPE,), (native_qmain.MIXED_SCOPE,),
    (native_qmain.MIXED_GEOMETRY_SCOPE,), (native_qmain.MIXED_CAMPAIGN_SCOPE,),
    (native_qmain.PADDED_PAIR_SCOPE,), (native_qmain.REVIEWED_CAMPAIGN_SCOPE,), (native_auto_entry.KIND,), (native_entry_portfolio.SCOPE,),
)




class NativeSetup(FrozenInput):
    """One initialization command shared by population and Health, before any Save."""

    generation: RunCalendarInitialPoolPreviewRequest
    numerics: Numerics | None = Field(default=None, exclude_if=lambda v: v is None)
    cohort_target: int | None = Field(default=None, ge=1, le=2000, exclude_if=lambda v: v is None)
    # Absence means the original future-only catalog. Never upgrade a Saved command.
    opening_intake: Literal["opening_intake.v1"] | None = Field(default=None, exclude_if=lambda v: v is None)
    weekly_rng: LogicalWeeklyRng | None = Field(default=None, exclude_if=lambda v: v is None)
    entry_result_format: EntryResultFormat | None = Field(default=None, exclude_if=lambda v: v is None)
    lifecycle_policy: PlayerLifecyclePolicy = PlayerLifecyclePolicy(
        policy_id="gen2-native.v1",
        automatic_retirement_age=46,
        provenance="Custom native Tour initialization",
        tour_entry_rule="turn_pro.v87",
    )
    command_id: str = "gen2-create"
    audit_label: str = "Admin"
    audit_reason: str = "Create a configured native Gen II Tour"
    initialization_policy: str = "fresh_without_history.v1"

    @model_validator(mode="after")
    def check_contract(self):
        if self.opening_intake is not None and self.cohort_target is None:
            raise ValueError("Opening intake requires an explicit cohort")
        if self.weekly_rng != "sport-rng.v3" and (self.cohort_target is not None or self.numerics is not None):
            raise ValueError("Explicit sport-rng.v3 required for cohort or candidate numerics")
        return self

    def fingerprint(self, run_id, branch_id):
        return canonical_hash(
            {"run_id": run_id, "branch_id": branch_id, "request": self.model_dump(mode="json")}
        )


@dataclass(frozen=True)
class Opening:
    head_id: str
    clock: RunCalendar
    payload: dict
    world: CalendarInitialWorldState
    lifecycle: dict[int, CalendarPlayerLifecycleState]
    health: CalendarInitialHealthState
    cp: GlobalCompetitionCheckpoint
    state: GlobalTourState
    evidence = None
    source: object = None


def _snapshot(documents, run_id, branch_id):
    # Existing configured-native v1 fingerprints require the original order.
    return snapshot_new_run_packages(documents, run_id, branch_id)


def _read_edition(entity, clock):
    if entity.scope == native_entry_portfolio.SCOPE:
        if (entity.entity_kind, entity.entity_schema_version) == (native_finals_reservation.KIND, 1):
            reservation = native_finals_reservation.NativeFinalsReservation.model_validate_json(u_text(entity.payload))
            if entity.references or (entity.source_entity_id, reservation.week.calendar) != (reservation.edition_id, clock):
                raise ValueError("Finals reservation source differs from its owned identity or calendar")
            return reservation
        if (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.SCOPE, 1):
            model = native_entry_portfolio.PortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.PADDED_KIND, 2):
            model = native_entry_portfolio.PaddedPortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.CROSS_KIND, 3):
            model = native_entry_portfolio.CrossWeekPortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.EXPLICIT_KIND, 4):
            model = native_entry_portfolio.ExplicitSchedulePortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.PHASE_KIND, 12):
            model = native_entry_portfolio.PhasePortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.SEEDED_PHASE_KIND, 13):
            model = native_entry_portfolio.SeededPhasePortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.RESERVED_PHASE_KIND, 14):
            model = native_entry_portfolio.ReservedPhasePortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.GENERAL_KIND, 5):
            model = native_entry_portfolio.GeneralSchedulePortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.REVIEWED_WC_KIND, 6):
            model = native_entry_portfolio.ReviewedMainWildCardPortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.REVIEWED_Q_WC_KIND, 7):
            model = native_entry_portfolio.ReviewedQualificationWildCardPortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.FAX_V03_PORTFOLIO_KIND, 8):
            model = native_entry_portfolio.ReviewedFaxV03PortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.SEEDED_KIND, 9):
            model = native_entry_portfolio.TemplateSeedPortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.OPENING_KIND, 10):
            model = native_entry_portfolio.OpeningPortfolioEdition
        elif (entity.entity_kind, entity.entity_schema_version) == (native_entry_portfolio.SEEDED_OPENING_KIND, 11):
            model = native_entry_portfolio.SeededOpeningPortfolioEdition
        else:
            raise ValueError("Entry Portfolio needs exact versioned owned Editions")
        edition = model.model_validate_json(u_text(entity.payload))
        if (entity.source_entity_id, edition.week.calendar) != (edition.edition_id, clock):
            raise ValueError("Entry Portfolio source differs from its owned identity or calendar")
        return edition
    if entity.scope == native_auto_entry.KIND:
        if entity.entity_kind != native_auto_entry.KIND or entity.entity_schema_version != 1:
            raise ValueError("Automatic Entry requires its exact versioned owned source")
        edition = native_auto_entry.AutoQMainSpec.model_validate_json(u_text(entity.payload))
        if (entity.source_entity_id, edition.week.calendar) != (edition.edition_id, clock):
            raise ValueError("Automatic Entry source does not own this Run calendar and Edition")
        return edition
    if entity.scope in (native_qmain.SCOPE, native_qmain.MIXED_SCOPE, native_qmain.MIXED_GEOMETRY_SCOPE,
                        native_qmain.MIXED_CAMPAIGN_SCOPE, native_qmain.PADDED_PAIR_SCOPE, native_qmain.REVIEWED_CAMPAIGN_SCOPE):
        if entity.entity_kind == native_qmain.KIND and entity.entity_schema_version == 1:
            model = native_qmain.NativeQMainSpec
        elif entity.entity_kind == native_qmain.KIND_V2 and entity.entity_schema_version == 2:
            model = native_qmain.ConfiguredNativeQMainSpec
        elif entity.entity_kind == native_qmain.CROSS_KIND and entity.entity_schema_version == 3:
            model = native_qmain.CrossWeekNativeQMainSpec
        elif entity.entity_kind == native_qmain.PADDED_KIND and entity.entity_schema_version == 4:
            model = native_qmain.PaddedNativeQMainSpec
        else:
            raise ValueError("Native Q/Main needs the exact versioned Package entity")
        edition = model.model_validate_json(u_text(entity.payload))
        if (
            entity.source_entity_id != edition.edition_id
            or edition.week.calendar != clock
        ):
            raise ValueError("Synthetic Q/Main Package differs from its owned identity or exact Run calendar")
        return edition
    edition = CalendarTourEdition.model_validate_json(u_text(entity.payload))
    if (
        entity.entity_kind != EDITION_KIND
        or entity.entity_schema_version != 2
        or entity.scope != EDITION_SCOPE
        or entity.source_entity_id != edition.edition_id
        or edition.schema_version != EDITION_KIND
        or not edition.ranked
        or edition.main_entrant_count not in (4, 8)
        or edition.week.calendar != clock
        or edition.announcement_week.ordinal <= 0
    ):
        raise ValueError("Edition Package requires a future, ranked 4/8-player Main on the exact Run calendar")
    return edition


def _read_edition_document(entities, clock, scope):
    if any((entity.scope,) != scope for entity in entities):
        raise ValueError("Native Edition Package requires the exact matching entity scope")
    if scope == (native_entry_portfolio.SCOPE,):
        sources = tuple(_read_edition(entity, clock) for entity in entities)
        reservations = tuple(source for source in sources if isinstance(source, native_finals_reservation.NativeFinalsReservation))
        ordinary = tuple(sorted((source for source in sources if not isinstance(
            source, native_finals_reservation.NativeFinalsReservation)), key=lambda edition: edition.edition_id))
        if len(reservations) > 1:
            return native_entry_portfolio.EntryPortfolio(ordinary, finals_reservations=tuple(sorted(
                reservations, key=lambda spec: (spec.week.ordinal, spec.edition_id))))
        return native_entry_portfolio.EntryPortfolio(ordinary, finals=reservations[0] if reservations else None)
    if scope == (native_qmain.PADDED_PAIR_SCOPE,):
        if len(entities) != 2:
            raise ValueError("Native padded Q/Main Package requires exactly two owned Editions")
        editions = tuple(sorted(
            (_read_edition(entity, clock) for entity in entities),
            key=lambda edition: edition.edition_id,
        ))
        return native_qmain.NativeQMainPaddedPair(editions)
    if scope in ((native_qmain.MIXED_SCOPE,), (native_qmain.MIXED_GEOMETRY_SCOPE,)):
        if len(entities) != 2:
            raise ValueError("Native mixed Q/Main Package requires exactly two owned Editions")
        editions = tuple(sorted(
            (_read_edition(entity, clock) for entity in entities),
            key=lambda edition: edition.edition_id,
        ))
        model = (native_qmain.NativeQMainMixedGeometryPair if scope == (native_qmain.MIXED_GEOMETRY_SCOPE,)
                 else native_qmain.NativeQMainMixedPair)
        return model(editions)
    if scope == (native_qmain.REVIEWED_CAMPAIGN_SCOPE,):
        if not 4 <= len(entities) <= 2 * native_qmain.MAX_REVIEWED_CAMPAIGN_GROUPS or len(entities) % 2:
            raise ValueError("Reviewed campaign requires four to twenty-four owned Editions in pairs")
        if any(entity.references for entity in entities):
            raise ValueError("Reviewed campaign Editions must be self-contained exact sources")
        groups = {}
        for entity in sorted(entities, key=lambda source: source.source_entity_id):
            edition = _read_edition(entity, clock)
            groups.setdefault(edition.announcement_week.ordinal, []).append(edition)
        return native_qmain.NativeQMainReviewedCampaign(tuple(
            native_qmain.reviewed_group(tuple(group)) for _, group in sorted(groups.items())
        ))
    if scope == (native_qmain.MIXED_CAMPAIGN_SCOPE,):
        if len(entities) != 6:
            raise ValueError("Native mixed campaign requires exactly six owned Editions")
        groups = {}
        for entity in sorted(entities, key=lambda source: source.source_entity_id):
            edition = _read_edition(entity, clock)
            groups.setdefault(edition.announcement_week.ordinal, []).append(edition)
        return native_qmain.NativeQMainMixedCampaign(tuple(
            native_qmain.NativeQMainMixedPair(tuple(group)) for _, group in sorted(groups.items())
        ))
    if len(entities) == 1:
        return _read_edition(entities[0], clock)
    if len(entities) in (2, 4) and scope == (native_qmain.SCOPE,):
        editions = tuple(sorted(
            (_read_edition(entity, clock) for entity in entities),
            key=lambda edition: edition.edition_id,
        ))
        if len(editions) == 2:
            return native_qmain.NativeQMainPair(editions)
        groups = tuple(native_qmain.NativeQMainPair(tuple(
            edition for edition in editions if edition.week.season_index == year
        )) for year in (0, 1))
        return native_qmain.NativeQMainTwoSeason(groups)
    raise ValueError("Native creation requires one Edition or one supported configured Q/Main pair or two-season source")


def _edition_members(pair):
    members = []
    for source in pair.editions:
        row = {"edition_id": source.edition_id, "edition_fingerprint": source.fingerprint}
        if plan := getattr(source, "main_close_declines", None):
            row["main_close_declines"] = {"schema_version": plan.schema_version, "count": len(plan.player_ids)}
        rule = getattr(source, "qualification_seed_rule", None)
        if rule and rule.qualification_fill_policy:
            row["qualification_fill_policy"] = rule.qualification_fill_policy
        if joint := getattr(source, "joint_entry", None):
            row["joint_entry"] = joint.model_dump(mode="json")
        members.append(row)
    return members


def _edition_evidence(package, edition):
    if isinstance(edition, native_fax_v03_reference.NativeFaxV03Reference):
        return edition.evidence()
    if isinstance(edition, native_qmain.NativeQMainReviewedCampaign):
        return {
            "schema_version": "native_qmain_reviewed_campaign_source.v1",
            "package_id": package.package_id,
            "source_fingerprint": package.source_fingerprint,
            "groups": [
                {"review_week": group.review_week.model_dump(mode="json"), "editions": _edition_members(group),
                 "template": native_qmain.REVIEWED_GROUP_TEMPLATES[type(group)]}
                for group in edition.groups
            ],
        }
    if isinstance(edition, native_qmain.NativeQMainMixedCampaign):
        return {
            "schema_version": "native_qmain_mixed_campaign_source.v1",
            "package_id": package.package_id,
            "source_fingerprint": package.source_fingerprint,
            "groups": [
                {"review_week": group.review_week.model_dump(mode="json"), "editions": _edition_members(group)}
                for group in edition.groups
            ],
        }
    if isinstance(edition, native_qmain.NativeQMainTwoSeason):
        return {
            "schema_version": "native_qmain_two_season_source.v1",
            "package_id": package.package_id,
            "source_fingerprint": package.source_fingerprint,
            "groups": [
                {"season_index": group.editions[0].week.season_index, "editions": _edition_members(group)}
                for group in edition.groups
            ],
        }
    if isinstance(edition, native_qmain.NativeQMainPair):
        if isinstance(edition, native_entry_portfolio.EntryPortfolio):
            if edition.finals_reservations:
                return {
                    "schema_version": "native_entry_portfolio_source.v3",
                    "package_id": package.package_id,
                    "source_fingerprint": package.source_fingerprint,
                    "editions": _edition_members(edition),
                    "finals_reservations": [
                        {"edition_id": spec.edition_id, "reservation_fingerprint": spec.fingerprint,
                         "portfolio_order_policy": spec.portfolio_order_policy}
                        for spec in edition.all_finals
                    ],
                }
            if edition.finals is not None:
                return {
                    "schema_version": "native_entry_portfolio_source.v2",
                    "package_id": package.package_id,
                    "source_fingerprint": package.source_fingerprint,
                    "editions": _edition_members(edition),
                    "finals": {"edition_id": edition.finals.edition_id,
                               "reservation_fingerprint": edition.finals.fingerprint,
                               **({"portfolio_order_policy": edition.finals.portfolio_order_policy}
                                  if edition.chronological_closure else {})},
                }
            schema = "native_entry_portfolio_source.v1"
        elif isinstance(edition, native_qmain.NativeQMainPaddedPair):
            schema = "native_qmain_padded_pair_source.v1"
        elif isinstance(edition, native_qmain.NativeQMainMixedGeometryPair):
            schema = "native_qmain_mixed_geometry_pair_source.v1"
        elif isinstance(edition, native_qmain.NativeQMainMixedPair):
            schema = "native_qmain_mixed_pair_source.v1"
        else:
            schema = "native_qmain_pair_source.v1"
        return {
            "schema_version": schema,
            "package_id": package.package_id,
            "source_fingerprint": package.source_fingerprint,
            "editions": _edition_members(edition),
        }
    return {
        "package_id": package.package_id,
        "source_fingerprint": package.source_fingerprint,
        "edition_id": edition.edition_id,
        "edition_fingerprint": edition.fingerprint,
    }


def _archived_opening_facts(edition, world, life, cp):
    if not isinstance(edition, native_entry_portfolio.EntryPortfolio):
        return {}
    from beta_engine.experiment_gen2.ordinary_template_carry import archived_specs, reconstruct_main

    specs = archived_specs(edition)
    if not specs:
        return {}
    archive = reconstruct_main(world, specs)
    return {
        "archived_main_fingerprint": archive.fingerprint,
        **native_entry_portfolio.prepare_opening_draw_facts(
            life, specs, archive, cp.competition_root.package_fingerprint,
        ),
    }


def _identities(name, clock, setup, source, edition_source):
    # Identical requests reproduce the same Run, independently of destination path.
    key = canonical_hash(
        {
            "schema": NATIVE_SCHEMA,
            "display_name": name,
            "calendar": clock.to_metadata(),
            "command": setup.model_dump(mode="json"),
            "world": source,
            **({"edition_package": edition_source} if edition_source is not None else {}),
        }
    )
    return tuple(f"{kind}-{key[:32]}" for kind in ("run", "branch", "saved-revision"))


def _prepare(name, clock, generation, edition_package, *, weekly_rng=None, entry_result_format=None,
             cohort_target=None, numerics=None):
    setup = NativeSetup(generation=generation, weekly_rng=weekly_rng, entry_result_format=entry_result_format,
                        opening_intake="opening_intake.v1" if cohort_target is not None else None,
                        cohort_target=cohort_target, numerics=numerics)
    with selected(selected_stream(weekly_rng, generation.seed, numerics)):
        return _opening(name, clock, setup, edition_package)


def _opening_roster(world, life, bootstrap):
    initial = tuple(derive_bootstrap_record(p, bootstrap) for p in world.players)
    if not isinstance(life, CalendarOpeningIntakeState):
        return initial
    arrivals = birth_sporting_records(life.birth_event, bootstrap)
    return tuple(sorted((*initial, *arrivals), key=lambda p: p.player_id))


def _opening(name, clock, setup, edition_package):
    name = normalize_run_display_name(name)
    adapter = WorldPackageRunAdapter(WorldPackageRegistryService())
    generation, cohort_target = setup.generation, setup.cohort_target
    document = adapter.build_document(generation.world_package_id)
    documents = [document]
    edition_source = None
    timeline, ranking_review = None, {}
    if edition_package is not None:
        if edition_package.explicit_scope == (native_fax_v03_reference.SCOPE,):
            if generation.world_package_id != OFFICIAL_FAX_WORLD_ID:
                raise ValueError("FAX v0.3 reference source requires the official FAX World")
            edition = native_fax_v03_reference.validate_document(edition_package, clock)
        else:
            if (
                edition_package.package_type != PackageType.CATEGORY
                or edition_package.package_id == document.package_id
                or edition_package.explicit_scope not in EDITION_SCOPES
            ):
                raise ValueError("Provide one distinct Category Package with an explicit native Tour scope")
            edition = _read_edition_document(edition_package.entities, clock, edition_package.explicit_scope)
            if isinstance(edition, native_entry_portfolio.EntryPortfolio):
                from beta_engine.experiment_gen2.native_ranking_plan import preview_plan

                timeline, ranking_review = preview_plan(edition_package, edition, clock)
        if isinstance(edition, native_qmain.QMAIN_PACKAGES):
            composed = isinstance(edition, native_qmain.QMAIN_COMPOSITIONS)
            pilots = edition.editions if composed else (edition,)
            population = edition.population if composed else edition.shape.population
            if generation.target_pool_size < population:
                raise ValueError("Native Q/Main requires enough generated players for its frozen geometry")
            # Preview and confirmation build the exact shared dated sources
            # before generating players or creating the parentless root.
            for source in pilots:
                source.source_event()
        edition_source = _edition_evidence(edition_package, edition)
    _check_entry_result_format(setup, edition if edition_package is not None else None)
    if edition_package is not None:
        documents.append(edition_package)
    run, branch, head = _identities(name, clock, setup, document.source_fingerprint, edition_source)
    packages = _snapshot(documents, run, branch)
    pool = RunCalendarInitialPoolPreviewService.preview_snapshot(adapter, packages, clock, generation)
    world = build_calendar_initial_population(run, branch, setup, pool)
    life = derive_calendar_bootstrap_lifecycle(world)
    source = None
    if cohort_target is not None:
        from beta_engine.experiment_gen2 import native_cohorts

        source = native_cohorts.generate(
            world, packages, clock, cohort_target, include_opening=setup.opening_intake is not None,
        )
        if setup.opening_intake is not None:
            life = admit_opening(life, source, world.world_package_id)
    health = build_fresh_calendar_health(world, life, setup)
    bootstrap = PlayerSportingBootstrapPolicy.model_validate(world.initial_turn_pro.sporting_bootstrap_policy)
    root = NativeSportingRoot(
        run_id=run,
        branch_id=branch,
        week=life.week,
        source_saved_head=head,
        source_initial_world_fingerprint=world.fingerprint,
        source_health_fingerprint=health.fingerprint,
        package_fingerprint=packages.fingerprint,
        bootstrap_policy=bootstrap,
        players=_opening_roster(world, life, bootstrap),
    )
    state, cp = upgrade(initial_tour(clock, root, life, life.week, timeline=timeline), root, head)
    payload = initial_saved_revision_payload(
        run_id=run,
        display_name=name,
        run_status=WORKING_RUN_STATUS,
        timeline_start_season=clock.start_year,
        timeline_end_season=clock.start_year + clock.season_count - 1,
        branch_id=branch,
        branch_display_name=INITIAL_BRANCH_DISPLAY_NAME,
        branch_status="active",
        run_calendar_metadata=clock.to_metadata(),
    )
    payload["content"] = {
        key: {"state": value.model_dump(mode="json"), "fingerprint": value.fingerprint}
        for key, value in (("initial_world", world), ("run_package_state", packages))
    }
    origin = {
        "run_id": run,
        "branch_id": branch,
        "revision_id": head,
        "display_name": name,
        "calendar": clock.to_metadata(),
        "command": setup.model_dump(mode="json"),
        "package_fingerprint": packages.fingerprint,
        "population_fingerprint": world.fingerprint,
        "lifecycle_fingerprint": life.fingerprint,
        "health_fingerprint": health.fingerprint,
        "sporting_root_fingerprint": root.fingerprint,
        "tour_root_fingerprint": state.competition_root_tour.fingerprint,
        "checkpoint_fingerprint": cp.fingerprint,
        "opening_state_fingerprint": canonical_hash(state.model_dump(mode="json")),
    }
    if ranking_review:
        origin["ranking_review"] = ranking_review
    if edition_source:
        if isinstance(edition, native_entry_portfolio.EntryPortfolio):
            edition.check_decline_roster(world)
        origin.update(_archived_opening_facts(edition, world, life, cp))
    if edition_source is not None:
        origin["edition_package"] = edition_source
    if source is not None:
        native_cohorts.install(payload, origin, source)
    return Opening(head, clock, payload, world, {0: life}, health, cp, state, source=source), origin


def _check_entry_result_format(setup, edition):
    if setup.entry_result_format is not None and not isinstance(edition, native_entry_portfolio.EntryPortfolio):
        raise ValueError("The v2 Entry result requires an owned native Entry Portfolio")


def _check_rng_history(setup, lifecycles, events):
    """Check the live window against the immutable creation command.

    The root audit reconstructs the closed prefix, including every archived week.
    """
    from beta_engine.domain.players.calendar_native_sporting_checkpoint import CalendarNativeSportingWeek

    stream = selected_stream(setup.weekly_rng, setup.generation.seed, setup.numerics)
    if any(life.sport_rng != stream for life in lifecycles):
        raise G2IntegrityError("Native lifecycle RNG differs from its authenticated origin")
    for event in events:
        if isinstance(event, CalendarNativeSportingWeek) and event.advance.weekly_rng != setup.weekly_rng:
            raise G2IntegrityError("Native weekly RNG differs from its authenticated origin")


def _check_root_origin(rt, initial, origin):
    if initial["kind"] == COMPACT_SNAPSHOT_BASE:
        cs = (initial.get("change_summary") or {}).get("compact_snapshot_origin")
        valid = isinstance(cs, dict) and cs.get("native_creation") == origin
        error = "Compact snapshot base differs from its authenticated native origin"
    else:
        valid = initial["kind"] == NATIVE_CREATION and initial["change_summary"]["native_creation"] == origin
        error = "Native opening differs from its authenticated root"
    if not valid or initial["top"] != rt.header["top"] or "migrated_from" in rt.summary["facts"]:
        raise G2IntegrityError(error)


def validate_origin(rt, *, expected_head):
    """Check the captured source and sporting owner without consulting the current registry."""
    origin = rt.summary["facts"]["native_creation"]
    chain = rt.store.authenticated_lineage(rt.run_id, rt.pointer_id, expected_head=expected_head)
    if not any((rid, root) == (rt.head_id, rt.head_root) for rid, root, _ in chain):
        raise G2IntegrityError("Native revision is outside the authenticated Branch history")
    _check_root_origin(rt, chain[-1][2], origin)
    root = rt.cp.competition_root
    packages = load_saved_run_package_state(rt.payload, run_id=rt.run_id, branch_id=rt.branch_id)
    if not packages or not 1 <= len(packages.package_versions) <= 2 or not rt.world:
        raise G2IntegrityError("Native creation requires one frozen World")
    world_version, *edition_versions = packages.package_versions
    if world_version.package_type != PackageType.WORLD or world_version.package_id != rt.world.world_package_id:
        raise G2IntegrityError("Native creation World has foreign provenance")
    edition = edition_source = None
    if edition_versions:
        version = edition_versions[0]
        entities = [e for e in packages.entities if e.source_package_id == version.package_id]
        if version.document_explicit_scope == (native_fax_v03_reference.SCOPE,):
            if world_version.package_id != OFFICIAL_FAX_WORLD_ID:
                raise G2IntegrityError("FAX v0.3 reference requires its owned FAX World")
            edition = native_fax_v03_reference.read_owned_reference(
                version, entities, clock=rt.clock, run_id=rt.run_id, branch_id=rt.branch_id,
            )
            if edition.publication_enabled:
                from beta_engine.experiment_gen2.native_fax_v03_publication import validate_saved_boundary

                if rt.header["kind"] not in (NATIVE_CREATION, COMPACT_SNAPSHOT_BASE, "calendar_tour_authority"):
                    raise G2IntegrityError("Reference publication requires normal native Saved transitions")
                validate_saved_boundary(rt, edition)
            elif rt.header["kind"] != NATIVE_CREATION:
                raise G2IntegrityError("FAX v0.3 v1 reference must remain an unplayed, parentless FAX opening")
            edition_source = edition.evidence()
        else:
            if (
                version.package_type != PackageType.CATEGORY
                or version.document_explicit_scope not in EDITION_SCOPES
                # Variable-size owned scopes enforce their exact supported
                # bounds in _read_edition_document, identically to Preview.
                or (version.document_explicit_scope not in (
                        (native_qmain.REVIEWED_CAMPAIGN_SCOPE,), (native_entry_portfolio.SCOPE,),
                    ) and len(entities) not in (
                        (6,) if version.document_explicit_scope == (native_qmain.MIXED_CAMPAIGN_SCOPE,) else (1, 2, 4)
                    ))
                or version.applied_entity_ids != tuple(sorted(entity.source_entity_id for entity in entities))
                or any(
                    (entity.scope,) != version.document_explicit_scope
                    or entity.provenance != "package"
                    or entity.references
                    or entity.content_fingerprint != entity.source_baseline_fingerprint
                    for entity in entities
                )
            ):
                raise G2IntegrityError("Native Edition Package has foreign provenance")
            edition = _read_edition_document(entities, rt.clock, version.document_explicit_scope)
            edition_source = _edition_evidence(version, edition)
            if isinstance(edition, native_entry_portfolio.EntryPortfolio):
                from beta_engine.experiment_gen2.native_ranking_plan import verify_plan

                verify_plan(version, edition, rt.state.competition_root_tour, origin)
    setup = NativeSetup.model_validate(origin["command"])
    from beta_engine.experiment_gen2 import native_cohorts

    native_cohorts.verify(rt, packages, origin, setup.cohort_target)
    _check_rng_history(setup, rt.lifecycle.values(), rt.cp.events)
    _check_entry_result_format(setup, edition)
    ids = _identities(origin["display_name"], rt.clock, setup, world_version.source_fingerprint, edition_source)
    if (
        not isinstance(root, NativeSportingRoot)
        or ids != (rt.run_id, rt.branch_id, origin["revision_id"])
        or rt.header["payload_schema_version"] != NATIVE_SCHEMA
        or (origin["run_id"], origin["branch_id"]) != (rt.run_id, rt.branch_id)
        or root.source_saved_head != origin["revision_id"]
        or root.fingerprint != origin["sporting_root_fingerprint"]
        or rt.state.competition_root_tour.fingerprint != origin["tour_root_fingerprint"]
        or rt.state.competition_root_tour.checkpoint_fingerprint != origin["sporting_root_fingerprint"]
        or rt.state.competition_root_saved_head != origin["revision_id"]
        or root.week.ordinal != 0
        or root.week.calendar != rt.clock
        or origin["calendar"] != rt.clock.to_metadata()
        or origin["package_fingerprint"] != packages.fingerprint
        or origin.get("edition_package") != edition_source
        or root.package_fingerprint != packages.fingerprint
        or origin["population_fingerprint"] != rt.world.fingerprint
        or root.source_initial_world_fingerprint != rt.world.fingerprint
        or origin["health_fingerprint"] != root.source_health_fingerprint
        or origin["lifecycle_fingerprint"] != rt.state.competition_root_tour.lifecycle_fingerprint
        or rt.payload["run"]["run_id"] != rt.run_id
        or rt.payload["run"]["viewer_branch_id"] != rt.branch_id
        or rt.payload["branch"]["branch_id"] != rt.branch_id
        or rt.payload["run"]["display_name"] != origin["display_name"]
        or not rt.world.lifecycle_policy.requires_turn_pro
        or setup.generation.seed != rt.world.bootstrap_seed
        or setup.lifecycle_policy != rt.world.lifecycle_policy
        or setup.weekly_rng != rt.world.weekly_rng
        or setup.numerics != rt.world.numerics
        or setup.entry_result_format != rt.world.entry_result_format
        or setup.fingerprint(rt.run_id, rt.branch_id) != rt.world.adoption_request_fingerprint
        or setup.generation.target_pool_size != len(rt.world.players)
        or setup.generation.world_package_id != rt.world.world_package_id
    ):
        raise G2IntegrityError("Native creation source mismatch")
    if rt.cp.week.ordinal == 0:
        _check_opening_intake(rt, root, setup)
    if rt.header["kind"] == NATIVE_CREATION:
        _check_opening(rt, root, origin)
    if not rt.display_only:
        pilot = edition if isinstance(edition, native_qmain.QMAIN_PACKAGES) else None
        verified_heads.check(rt, chain, lambda owned: native_qmain.verify_live_sources(rt, pilot, owned))
    return edition


def _check_opening_intake(rt, root, setup):
    # Also covers W1 Restore and Fork, whose revision IDs differ from creation.
    if setup.opening_intake is None:
        if isinstance(rt.lifecycle.get(0), CalendarOpeningIntakeState):
            raise G2IntegrityError("Unreviewed opening intake")
        return
    pool = derive_calendar_bootstrap_lifecycle(rt.world)
    expected = admit_opening(pool, rt.source, rt.world.world_package_id)
    bootstrap = PlayerSportingBootstrapPolicy.model_validate(rt.world.initial_turn_pro.sporting_bootstrap_policy)
    if (
        len(rt._saved_life) != 1
        or len(rt._saved_health) != 1
        or root.bootstrap_policy != bootstrap
        or rt.lifecycle.get(0) != expected
        or rt.health != build_fresh_calendar_health(rt.world, expected, setup)
        or root.players != _opening_roster(rt.world, expected, bootstrap)
    ):
        raise G2IntegrityError("Native opening intake differs from its World and signed source")


def _check_opening(rt, root, origin):
    if (
        rt.cp.events
        or rt.state.receipts
        or rt.state.transitions
        or rt.state.editions
        or len(rt.lifecycle) != 1
        or len(rt._saved_health) != 1
        or rt.cp.week != root.week
        or rt.state.week != root.week
        or rt.head_id != origin["revision_id"]
        or rt.cp_fp != origin["checkpoint_fingerprint"]
        or canonical_hash(rt.state.model_dump(mode="json")) != origin["opening_state_fingerprint"]
        or rt.lifecycle[0].fingerprint != origin["lifecycle_fingerprint"]
        or rt.health.request_fingerprint != rt.world.adoption_request_fingerprint
        or rt.health.source_initial_world_fingerprint != rt.world.fingerprint
        or rt.state.lifecycle_fingerprint != rt.lifecycle[0].fingerprint
        or rt.health.fingerprint != origin["health_fingerprint"]
    ):
        raise G2IntegrityError("Native creation does not reproduce its reviewed opening")


def _require_unused_destination(target):
    # A surviving journal or WAL belongs to another database, even if its main file is absent.
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = target.with_name(target.name + suffix)
        if path.exists() or path.is_symlink():
            raise FileExistsError(path)


def create(
    target: Path,
    *,
    name: str,
    clock: RunCalendar,
    generation: RunCalendarInitialPoolPreviewRequest,
    confirmation: str | None = None,
    edition_package: CanonicalPackageDocument | None = None,
    # Sole persisted selector. Missing = checkpoint.v1. Only an explicit
    # sport-rng.v3 request opts into player streams and portable match RNG.
    weekly_rng: LogicalWeeklyRng | None = "logical-week.v2",
    cohort_target: int | None = None,
    numerics: Numerics | None = None,
    # Experimental and off: "entry_portfolio_result.v2" stops repeating the
    # Entry lists of drawn Editions. It cannot be changed after creation.
    entry_result_format: EntryResultFormat | None = None,
):
    """Preview without I/O to the destination, or atomically publish exactly the reviewed opening."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, write_initial_root

    target = target.absolute()
    _require_unused_destination(target)
    opening, origin = _prepare(name, clock, generation, edition_package, weekly_rng=weekly_rng,
                               entry_result_format=entry_result_format, cohort_target=cohort_target, numerics=numerics)
    review = canonical_hash(origin)
    if confirmation is None:
        return {**origin, "preview_fingerprint": review, "preview_only": True}
    if confirmation != review:
        raise ValueError("Creation inputs changed. Review the current opening again.")
    run, branch = origin["run_id"], origin["branch_id"]
    facts = {
        "initial_ranking_ordinal": 0,
        "root_prefix_verified": True,
        "root_counts": {"receipts": 0, "transitions": 0, "rankings": 1},
        "native_creation": origin,
    }
    with TemporaryDirectory(dir=target.parent, prefix=".gen2-create-") as folder:
        path = Path(folder) / "new.sqlite"
        with closing(L5Store(path, create=True, run_id=run)) as store:
            with closing(L5Runtime(store, run, branch)) as rt:
                written = write_initial_root(
                    opening,
                    rt,
                    run,
                    branch,
                    facts,
                    kind=NATIVE_CREATION,
                    change={"native_creation": origin},
                    payload_schema=NATIVE_SCHEMA,
                )
        with closing(L5Store(path, run_id=run)) as store:
            with closing(L5Runtime.open(store, run, branch)) as rt:
                if rt.pending or rt.head_id != opening.head_id or rt.head_root != written["root"]:
                    raise G2IntegrityError("Creation produced an unexpected Saved head")
                audit_checkpoint(store, run, rt.head_id, rt.head_root)
            if store.db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise G2IntegrityError("Invalid SQLite file")
        _require_unused_destination(target)
        os.link(path, target)
    return {**origin, "root": written["root"], "preview_fingerprint": review, "preview_only": False}
