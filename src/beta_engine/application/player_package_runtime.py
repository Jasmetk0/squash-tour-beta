"""Prepare Player runtime beside the existing Package authority transaction.

Preview performs reads only. The caller owns CAS, receipts, commit/rollback and
the Working Draft update. Source snapshot, allocated IDs and runtime installation
must be committed together by RunPackageService.confirm.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from beta_engine.domain.players.player_package_runtime import (
    PlayerPackageInitialWorldState,
    PlayerPackageOpeningPremise,
    PlayerPackageRuntimeCountry,
    PlayerPackageRuntimePlayer,
    PlayerRuntimeDateMapping,
    derive_player_package_lifecycle,
    effective_player_dates,
    package_runtime_player_id,
    player_package_lifecycle_policy,
    _source_definition,
)
from beta_engine.domain.run_packages import CanonicalPackageDocument, RunPackageState, canonical_hash


def _selected_players(document, selected_entities):
    available = {
        leaf.package_id + "/" + entity.source_entity_id: (leaf, entity)
        for leaf in document.leaf_documents()
        for entity in leaf.entities
    }
    selected = set(available if selected_entities is None else selected_entities)
    if selected - set(available):
        raise ValueError("Player runtime selection contains an unreviewed entity")
    return {
        label: available[label] for label in sorted(selected)
        if available[label][0].package_type.value == "Player"
    }


def _date_mappings(value, selected):
    if value is None:
        return {}
    if type(value) is not dict or set(value) - set(selected):
        raise ValueError("Player date mappings must belong to selected Player entities")
    return {
        label: (
            mapping if isinstance(mapping, PlayerRuntimeDateMapping)
            else PlayerRuntimeDateMapping.model_validate(mapping)
        )
        for label, mapping in value.items()
    }


def player_runtime_request_fingerprint(
    *, run_id: str, branch_id: str, document: CanonicalPackageDocument,
    selected_entities: tuple[str, ...] | None, command_id: str,
    date_mappings: dict[str, Any] | None = None,
) -> str:
    selected = _selected_players(document, selected_entities)
    mappings = _date_mappings(date_mappings, selected)
    return canonical_hash({
        "schema_version": "player_runtime_intent.v1",
        "run_id": run_id, "branch_id": branch_id,
        "document_fingerprint": document.source_fingerprint,
        "selected_entities": sorted(selected),
        "command_id": command_id,
        "date_mappings": {
            label: mapping.model_dump(mode="json")
            for label, mapping in sorted(mappings.items())
        },
    })


def build_player_runtime(
    *, run_id: str, branch_id: str, calendar, document: CanonicalPackageDocument,
    selected_entities: tuple[str, ...] | None, candidate_state: RunPackageState,
    command_id: str, date_mappings: dict[str, Any] | None = None,
) -> PlayerPackageInitialWorldState | None:
    """Pure candidate construction using IDs already allocated by Package authority."""
    selected = _selected_players(document, selected_entities)
    mappings = _date_mappings(date_mappings, selected)
    if not selected:
        return None
    if (candidate_state.run_id, candidate_state.branch_id) != (run_id, branch_id):
        raise ValueError("Player runtime candidate Package state belongs to another Branch")
    entities = {
        (entity.source_package_id, entity.source_entity_id): entity
        for entity in candidate_state.entities
    }
    countries = {}
    players = []
    for label, (leaf, source) in selected.items():
        entity = entities.get((leaf.package_id, source.source_entity_id))
        if entity is None:
            raise ValueError("Selected Player has no allocated Run Package identity")
        definition = _source_definition(entity)
        representation = definition["sporting_representation"]
        if representation["kind"] != "Country":
            raise ValueError(label + ": this runtime version supports Country representation only")

        def resolve_country(ref):
            key = (ref["source_package_id"], ref["source_entity_id"])
            target = entities.get(key)
            if (
                target is None or target.entity_kind != "world.country.v1"
                or target.entity_schema_version < ref["minimum_schema_version"]
            ):
                raise ValueError(label + ": country reference is not resolved in candidate Run state")
            snapshot = PlayerPackageRuntimeCountry(source_entity=target)
            countries[target.run_local_id] = snapshot
            return snapshot

        origin = resolve_country(definition["origin_country_ref"])
        sporting = resolve_country(representation["country_ref"])
        mapping = mappings.get(label)
        effective = effective_player_dates(definition, calendar, mapping)
        players.append(PlayerPackageRuntimePlayer(
            run_id=run_id,
            player_id=package_runtime_player_id(run_id=run_id, entity=entity),
            source_entity=entity, calendar=calendar, date_mapping=mapping,
            birth_year=effective.birth_year, birth_year_week=effective.birth_year_week,
            baseline_as_of=effective.as_of,
            origin_country_run_local_id=origin.source_entity.run_local_id,
            origin_country_code=origin.code,
            representation_country_run_local_id=sporting.source_entity.run_local_id,
            representation_country_code=sporting.code,
        ))
    players.sort(key=lambda player: player.player_id)
    return PlayerPackageInitialWorldState(
        run_id=run_id, branch_id=branch_id, run_calendar=calendar,
        season=calendar.label(0), players=tuple(players),
        countries=tuple(countries[key] for key in sorted(countries)),
        lifecycle_policy=player_package_lifecycle_policy(),
        opening_premise=PlayerPackageOpeningPremise(
            professional_player_ids=tuple(
                player.player_id for player in players
                if player.definition["baseline"]["lifecycle_status"] == "tour_player"
            )
        ),
        adopted_by_command_id=command_id,
        adoption_request_fingerprint=player_runtime_request_fingerprint(
            run_id=run_id, branch_id=branch_id, document=document,
            selected_entities=selected_entities, command_id=command_id,
            date_mappings=date_mappings,
        ),
    )


@dataclass(frozen=True, slots=True)
class PreparedPlayerRuntime:
    world: PlayerPackageInitialWorldState
    lifecycle: object
    review: dict[str, Any]
    already_materialized: bool


def _prepared(world, *, selected, already_materialized):
    lifecycle = derive_player_package_lifecycle(world)
    rows = []
    for player in world.players:
        if player.source_label not in selected:
            continue
        definition = player.definition
        source_width = definition["time_basis"]["weeks_per_year"]
        source_as_of = definition["baseline"]["as_of"]
        source_age_weeks = (
            (source_as_of["year"] - definition["birth_year"]) * source_width
            + source_as_of["year_week"] - definition["birth_year_week"]
        )
        rows.append({
            "source_label": player.source_label,
            "run_local_id": player.source_entity.run_local_id,
            "player_id": player.player_id,
            "display_name": player.name,
            "source_time_basis": definition["time_basis"],
            "source_birth": {"year": definition["birth_year"], "year_week": definition["birth_year_week"]},
            "source_as_of": source_as_of,
            "source_age_years": source_age_weeks // source_width,
            "source_age_weeks": source_age_weeks,
            "target_birth": {"year": player.birth_year, "year_week": player.birth_year_week},
            "target_as_of": player.baseline_as_of.model_dump(mode="json"),
            "explicit_date_mapping": (
                player.date_mapping.model_dump(mode="json") if player.date_mapping is not None else None
            ),
            "age_years": player.age_years_at_season_start,
            "age_weeks": player.age_weeks_at_season_start,
            "origin_country_ref": definition["origin_country_ref"],
            "sporting_representation": definition["sporting_representation"],
            "origin_country_run_local_id": player.origin_country_run_local_id,
            "representation_country_run_local_id": player.representation_country_run_local_id,
            "lifecycle_status": definition["baseline"]["lifecycle_status"],
            "locked_from_initial_pool": True,
            "attributes_changed": False,
            "state": "unchanged" if already_materialized else "new",
        })
    review = {
        "schema_version": "player_runtime_review.v1",
        "run_id": world.run_id, "branch_id": world.branch_id,
        "target_calendar": world.run_calendar.to_metadata(),
        "initial_world_fingerprint": world.fingerprint,
        "lifecycle_fingerprint": lifecycle.fingerprint,
        "already_materialized": already_materialized,
        "players": sorted(rows, key=lambda row: row["source_label"]),
        "working_change": not already_materialized,
        "save_is_explicit": True,
        "capabilities": {
            "opening_standalone_match": True,
            "tour_or_week_progression": False,
            "world_or_neutral_representation": False,
        },
    }
    review["review_fingerprint"] = canonical_hash(review)
    return PreparedPlayerRuntime(world, lifecycle, review, already_materialized)


def reject_replacement_of_materialized_players(
    session, *, run_id: str, branch_id: str,
    old: RunPackageState | None, new: RunPackageState | None,
) -> None:
    """Definitions-only application cannot reset or detach a materialized player."""
    from beta_engine.infrastructure.db.initial_world_state import get_initial_world

    world = get_initial_world(session, run_id=run_id, branch_id=branch_id)
    if not isinstance(world, PlayerPackageInitialWorldState):
        return
    for state in (old, new):
        if state is None or (state.run_id, state.branch_id) != (run_id, branch_id):
            raise ValueError("Materialized Player mappings cannot be removed")
        entities = {
            (entity.source_package_id, entity.source_entity_id): entity
            for entity in state.entities
        }
        for player in world.players:
            source = player.source_entity
            entity = entities.get((source.source_package_id, source.source_entity_id))
            if entity is None or (
                entity.run_local_id != source.run_local_id
                or entity.content_fingerprint != source.content_fingerprint
            ):
                raise ValueError(
                    player.source_label + ": materialized definition is immutable; keep_run is required"
                )


def prepare_player_runtime(
    session, repository, *, run_id: str, branch_id: str,
    document: CanonicalPackageDocument, selected_entities: tuple[str, ...] | None,
    candidate_state: RunPackageState, command_id: str,
    request_fingerprint: str | None = None,
    date_mappings: dict[str, Any] | None = None,
) -> PreparedPlayerRuntime | None:
    """Read-only preparation; exact retries are resolved before prestart gates."""
    from beta_engine.application.run_calendar_read_authority import resolve_saved_run_calendar
    from beta_engine.infrastructure.db.initial_world_state import get_initial_world
    from beta_engine.infrastructure.db.models import (
        AuthoritativeWorldStateModel, BranchSavedRevisionModel,
        CalendarPlayerSportingCheckpointModel, CalendarStandaloneMatchModel,
        CalendarTourAuthorityModel, OfficialRankingCandidateModel,
        PlayerHealthWeekStateModel, PlayerLifecycleWeekStateModel,
        PlayerSportingWeekStateModel, RunBranchModel, RunContainerModel, SimulationSlotModel,
    )

    selected = _selected_players(document, selected_entities)
    mappings = _date_mappings(date_mappings, selected)
    if not selected:
        return None
    expected = player_runtime_request_fingerprint(
        run_id=run_id, branch_id=branch_id, document=document,
        selected_entities=selected_entities, command_id=command_id, date_mappings=date_mappings,
    )
    if request_fingerprint is not None and request_fingerprint != expected:
        raise ValueError("Player runtime intent fingerprint differs from reviewed input")
    if (candidate_state.run_id, candidate_state.branch_id) != (run_id, branch_id):
        raise ValueError("Player runtime candidate belongs to another Branch")
    current = get_initial_world(session, run_id=run_id, branch_id=branch_id)
    if current is not None:
        if not isinstance(current, PlayerPackageInitialWorldState):
            raise ValueError("Player runtime cannot overwrite an existing population")
        installed = {player.source_label: player for player in current.players}
        candidates = {
            entity.source_package_id + "/" + entity.source_entity_id: entity
            for entity in candidate_state.entities
        }
        if not set(selected) <= set(installed):
            raise ValueError("Appending to an existing population requires a later runtime version")
        for label in selected:
            player, entity = installed[label], candidates.get(label)
            if entity is None or (
                entity.run_local_id != player.source_entity.run_local_id
                or entity.content_fingerprint != player.source_entity.content_fingerprint
            ):
                raise ValueError(label + ": import cannot reset a materialized player")
            if label in mappings and mappings[label] != PlayerRuntimeDateMapping(
                birth_year=player.birth_year, birth_year_week=player.birth_year_week,
                as_of=player.baseline_as_of,
            ):
                raise ValueError(label + ": import cannot remap an existing player's dates")
        return _prepared(current, selected=selected, already_materialized=True)

    run, branch = session.get(RunContainerModel, run_id), session.get(RunBranchModel, branch_id)
    if (
        run is None or branch is None or branch.run_id != run_id
        or run.read_only or run.storage_kind != "custom_local" or run.status != "working"
        or branch.read_only or branch.status != "active"
    ):
        raise ValueError("Player materialization requires a writable prestart custom Run/Branch")
    revision = repository._validated_branch_revision_state_in_session(session=session, branch=branch)
    head = session.get(BranchSavedRevisionModel, branch.saved_head_revision_id)
    if head is None or head.payload_schema_version in ("native_fork_saved_root.v1", "native_fork_saved_root.v2"):
        raise ValueError("Player runtime cannot write a native fork aggregate")
    if revision.saved_revision.payload.get("content", {}).get("initial_world") is not None:
        raise ValueError("A Saved population cannot be replaced by a missing live row")
    calendar = resolve_saved_run_calendar(
        session, run_id=run_id, branch_id=branch_id, _repository=repository
    )
    for model in (
        PlayerLifecycleWeekStateModel, PlayerHealthWeekStateModel, PlayerSportingWeekStateModel,
        SimulationSlotModel, OfficialRankingCandidateModel, AuthoritativeWorldStateModel,
        CalendarPlayerSportingCheckpointModel, CalendarStandaloneMatchModel, CalendarTourAuthorityModel,
    ):
        if session.scalar(select(model.run_id).where(
            model.run_id == run_id, model.branch_id == branch_id
        ).limit(1)) is not None:
            raise ValueError("Player materialization requires an empty player/sporting workspace")
    world = build_player_runtime(
        run_id=run_id, branch_id=branch_id, calendar=calendar, document=document,
        selected_entities=selected_entities, candidate_state=candidate_state,
        command_id=command_id, date_mappings=date_mappings,
    )
    return _prepared(world, selected=selected, already_materialized=False)


def apply_player_runtime(session, prepared: PreparedPlayerRuntime | None) -> None:
    """Join the caller's existing transaction; never commit or increment Draft."""
    if prepared is None or prepared.already_materialized:
        return
    from beta_engine.infrastructure.db.initial_world_state import put_initial_world
    from beta_engine.infrastructure.db.player_lifecycle_state import put_lifecycle

    put_initial_world(session, prepared.world)
    put_lifecycle(session, prepared.lifecycle)
