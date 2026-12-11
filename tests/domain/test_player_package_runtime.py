"""Synthetic authored source and real MatchEngine checks for Player runtime v1."""
from __future__ import annotations

import json
from copy import deepcopy

import pytest

from beta_engine.application.player_package_runtime import build_player_runtime, player_runtime_request_fingerprint
from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.models import MatchContext
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.calendar_lifecycle import CalendarInitialProfessionalIdentity
from beta_engine.domain.players.player_package_match import (
    PlayerPackageCanonicalMatchSource, PlayerPackageStandaloneMatch,
    player_package_match_anchor, player_package_participant, verify_player_package_match,
)
from beta_engine.domain.players.player_package_runtime import (
    PlayerPackageInitialWorldState, authored_player_sporting_record,
    derive_player_package_lifecycle,
)
from beta_engine.domain.run_packages import (
    AppliedPackageVersion, CanonicalPackageDocument, PackageEntity, PackageType,
    RunPackageEntity, RunPackageState, SourceReference, canonical_hash,
)


pytestmark = pytest.mark.pr_critical


def sources(width=52):
    offset = 1 if width == 52 else 37
    refs = [
        SourceReference(
            source_package_id="synthetic-world", source_entity_id=code,
            expected_entity_kind="world.country.v1", minimum_schema_version=1,
        )
        for code in ("AAA", "BBB")
    ]
    world = CanonicalPackageDocument(
        package_type=PackageType.WORLD, package_id="synthetic-world", source_version=1,
        provenance={"synthetic": True}, explicit_scope=("countries",),
        entities=tuple(PackageEntity(
            source_entity_id=code, entity_kind="world.country.v1", scope="countries",
            payload={
                "code": code, "name": "Synthetic " + code, "region": "synthetic-region",
                "population": 1000000, "rating_scale": "country_ratings_1_10.v2",
                "squash_popularity": 5, "squash_access": 5, "development_quality": 5,
                "competition_quality": 5, "elite_support": 5, "squash_tradition": 5,
            },
        ) for code in ("AAA", "BBB")),
    )
    players = []
    for index, status in enumerate(("prospect", "tour_player")):
        payload = {
            "time_basis": {
                "schema_version": "player_time_basis.v1",
                "weeks_per_year": width, "season_start_year_week": offset,
            },
            "given_name": "Alex", "family_name": "Synthetic " + str(index),
            "nickname": None, "birth_year": 1980, "birth_year_week": 17,
            "origin_country_ref": refs[0].model_dump(mode="json"),
            "sporting_representation": {
                "kind": "Country", "country_ref": refs[1].model_dump(mode="json"), "reason_code": None,
            },
            "handedness": "left", "height_cm": 180, "weight_kg": 73,
            "play_style": "balanced", "archetype": "all_rounder",
            "baseline": {
                "as_of": {"year": 2000, "year_week": offset},
                "attributes": [
                    [name, (ordinal * 7 + index * 13) % 201]
                    for ordinal, name in enumerate(CANONICAL_PLAYER_ATTRIBUTES)
                ],
                "potential_label": "L+", "potential_ovr": 0,
                "development_timing": "Late Bloomer",
                "current_form": 115, "long_term_form_norm": 90,
                "match_sharpness": 77, "long_term_fatigue": 11,
                "lifecycle_status": status,
                "behaviour_traits": {
                    "professionalism": 0.1, "ambition": 0.2, "travel_tolerance": 0.3,
                    "schedule_aggression": 0.4, "injury_proneness": 0.5, "resilience": 0.6,
                },
                "health_initialization": "fresh_without_imported_history",
            },
            "definition_provenance": {"origin": "manual", "synthetic": True},
        }
        players.append(PackageEntity(
            source_entity_id="player-" + str(index), entity_kind="player.definition.v1",
            scope="players", payload=payload, references=tuple(refs),
        ))
    document = CanonicalPackageDocument(
        package_type=PackageType.PLAYER, package_id="synthetic-players", source_version=1,
        provenance={"synthetic": True}, explicit_scope=("players",), entities=tuple(players),
    )
    return world, document


def candidate(world, document, *, run_id="run-a", branch_id="branch-a"):
    entities, versions = [], []
    for package in (world, document):
        versions.append(AppliedPackageVersion(
            package_type=package.package_type, package_id=package.package_id,
            source_version=package.source_version, source_fingerprint=package.source_fingerprint,
            document_explicit_scope=package.explicit_scope,
            applied_entity_ids=tuple(entity.source_entity_id for entity in package.entities),
            provenance=package.provenance,
        ))
        for entity in package.entities:
            entities.append(RunPackageEntity(
                run_local_id=len(entities) + 1,
                source_package_id=package.package_id, source_package_version=package.source_version,
                source_package_fingerprint=package.source_fingerprint,
                source_entity_id=entity.source_entity_id, entity_kind=entity.entity_kind,
                entity_schema_version=entity.entity_schema_version, scope=entity.scope,
                payload=deepcopy(entity.payload), references=entity.references,
                source_baseline_fingerprint=entity.fingerprint,
            ))
    return RunPackageState(
        run_id=run_id, branch_id=branch_id, entities=tuple(entities), package_versions=tuple(versions)
    )


def population(width=52, *, run_id="run-a", source=None, state=None, selected=None, mappings=None, calendar=None):
    world_doc, document = sources(width) if source is None else source
    state = candidate(world_doc, document, run_id=run_id) if state is None else state
    return build_player_runtime(
        run_id=run_id, branch_id="branch-a",
        calendar=calendar or RunCalendar(width, 1 if width == 52 else 37, 2000, 50),
        document=document, selected_entities=selected, candidate_state=state,
        command_id="import-synthetic-1", date_mappings=mappings,
    )


@pytest.mark.parametrize("width", (52, 61))
def test_exact_authored_baseline_survives_materialization_and_json(width):
    source = sources(width)
    original = source[1].model_dump_json()
    world = population(width, source=source)
    decoded = PlayerPackageInitialWorldState.model_validate_json(world.model_dump_json())
    assert decoded.fingerprint == world.fingerprint
    assert source[1].model_dump_json() == original
    by_source = {player.source_entity.source_entity_id: player for player in world.players}
    for definition in source[1].entities:
        player = by_source[definition.source_entity_id]
        record = authored_player_sporting_record(player)
        assert record.attributes == tuple(tuple(pair) for pair in definition.payload["baseline"]["attributes"])
        assert record.potential_ovr == 0
        assert record.potential_identity == "L+"
        assert record.development_timing == "Late Bloomer"
        assert (record.current_form, record.long_term_form_norm, record.match_sharpness, record.long_term_fatigue) == (115, 90, 77, 11)
        assert player.origin_country_code == "AAA" and player.country_code == "BBB"
        assert player.origin_country_run_local_id != player.representation_country_run_local_id
        assert player.locked_from_initial_pool
        assert player.definition["baseline"]["behaviour_traits"] == definition.payload["baseline"]["behaviour_traits"]


def test_two_runs_get_distinct_runtime_ids_and_professional_tokens():
    source = sources()
    left, right = population(source=source), population(source=source, run_id="run-b")
    assert {player.player_id for player in left.players}.isdisjoint(player.player_id for player in right.players)
    left_life, right_life = derive_player_package_lifecycle(left), derive_player_package_lifecycle(right)
    left_pro = next(player for player in left_life.players if isinstance(player, CalendarInitialProfessionalIdentity))
    right_pro = next(player for player in right_life.players if isinstance(player, CalendarInitialProfessionalIdentity))
    assert left_pro.tie_break_token != right_pro.tie_break_token
    assert len(left.opening_premise.professional_player_ids) == 1
    assert left_life.predecessor_fingerprint is None
    assert left.opening_premise.origin == "authored_source_baseline"
    assert {player.source_label: player.source_entity.payload for player in left.players} == {
        player.source_label: player.source_entity.payload for player in right.players
    }


def test_virtual_preview_does_not_depend_on_aggregate_versions_or_fingerprint():
    source = sources()
    state = candidate(*source)
    actual = population(source=source, state=state)
    virtual = state.model_copy(update={"package_versions": ()})
    reviewed = population(source=source, state=virtual)
    assert reviewed.fingerprint == actual.fingerprint
    # Another Branch allocating a Run ID between review and confirm changes
    # the materialization proof rather than silently changing the selected IDs.
    entities = tuple(
        entity.model_copy(update={"run_local_id": entity.run_local_id + 10})
        if entity.entity_kind == "player.definition.v1" else entity
        for entity in state.entities
    )
    changed = population(source=source, state=state.model_copy(update={"entities": entities}))
    assert changed.fingerprint != reviewed.fingerprint


def test_explicit_calendar_mapping_preserves_source_and_never_develops_attributes():
    source = sources(61)
    original = source[1].model_dump_json()
    with pytest.raises(ValueError, match="explicit reviewed target"):
        population(source=source, calendar=RunCalendar.earth_default())
    mappings = {
        "synthetic-players/" + entity.source_entity_id: {
            "birth_year": 1980, "birth_year_week": 52,
            "as_of": {"year": 2000, "year_week": 1},
        }
        for entity in source[1].entities
    }
    world = population(source=source, calendar=RunCalendar.earth_default(), mappings=mappings)
    assert source[1].model_dump_json() == original
    assert all(player.birth_year_week == 52 for player in world.players)
    assert all(player.definition["birth_year_week"] == 17 for player in world.players)
    assert all(player.age_years_at_season_start == 19 for player in world.players)
    for player in world.players:
        assert authored_player_sporting_record(player).attributes == tuple(
            tuple(pair) for pair in player.definition["baseline"]["attributes"]
        )


@pytest.mark.parametrize("mapping", (
    {"birth_year": 1980, "birth_year_week": 53, "as_of": {"year": 2000, "year_week": 1}},
    {"birth_year": 1980, "birth_year_week": 1, "as_of": {"year": 2000, "year_week": 2}},
    {"birth_year": 1985, "birth_year_week": 1, "as_of": {"year": 2000, "year_week": 1}},
    {"birth_year": 1954, "birth_year_week": 1, "as_of": {"year": 2000, "year_week": 1}},
    {"birth_year": True, "birth_year_week": 1, "as_of": {"year": 2000, "year_week": 1}},
))
def test_invalid_target_dates_fail_without_clamping(mapping):
    source = sources()
    original = source[1].source_fingerprint
    with pytest.raises(ValueError):
        population(source=source, mappings={"synthetic-players/player-0": mapping})
    assert source[1].source_fingerprint == original


def test_complete_independent_selection_ignores_unselected_draft():
    world_doc, document = sources()
    entities = (document.entities[0], document.entities[1].model_copy(update={"payload": {}, "references": ()}))
    document = document.model_copy(update={"entities": entities})
    world = population(source=(world_doc, document), selected=("synthetic-players/player-0",))
    assert len(world.players) == 1
    with pytest.raises(ValueError, match="complete valid definition"):
        population(source=(world_doc, document))


def test_country_reference_must_resolve_to_actual_typed_run_snapshot():
    source = sources()
    state = candidate(*source)
    missing = state.model_copy(update={"entities": tuple(
        entity for entity in state.entities if entity.source_entity_id != "AAA"
    )})
    with pytest.raises(ValueError, match="country reference"):
        population(source=source, state=missing)
    world = population(source=source)
    raw = json.loads(world.model_dump_json())
    raw["players"][0]["origin_country_code"] = "BBB"
    with pytest.raises(ValueError, match="country role"):
        PlayerPackageInitialWorldState.model_validate_json(json.dumps(raw))


def test_draft_world_and_neutral_sources_do_not_claim_runtime_support():
    world_doc, document = sources()
    raw = deepcopy(document.entities[0].payload)
    raw["sporting_representation"] = {
        "kind": "World", "country_ref": None, "reason_code": "synthetic-open-representation",
    }
    entity = document.entities[0].model_copy(update={
        "payload": raw, "references": (document.entities[0].references[0],),
    })
    document = document.model_copy(update={"entities": (entity,)})
    with pytest.raises(ValueError, match="Country representation"):
        population(source=(world_doc, document))


def test_source_and_mapping_intent_hash_has_no_preview_recursion():
    _world_doc, document = sources()
    inputs = dict(
        run_id="run-a", branch_id="branch-a", document=document,
        selected_entities=None, command_id="import-synthetic-1", date_mappings=None,
    )
    assert player_runtime_request_fingerprint(**inputs) == population().adoption_request_fingerprint
    assert player_runtime_request_fingerprint(**inputs) != player_runtime_request_fingerprint(
        **{**inputs, "command_id": "another-command"}
    )


@pytest.mark.parametrize("width", (52, 61))
def test_real_match_uses_exact57_and_replays_its_saved_json(width):
    world = population(width)
    ids = tuple(player.player_id for player in world.players)
    source = PlayerPackageCanonicalMatchSource.from_world(world, ids)
    projections = tuple(source.project(player_id) for player_id in ids)
    assert projections[0].canonical_attributes == source.records[0].attributes
    assert projections[0].hidden_career_traits is None
    context = MatchContext(
        match_id="synthetic-exhibition",
        player_a=player_package_participant(projections[0]),
        player_b=player_package_participant(projections[1]),
        best_of=5, games_to=11, win_by=2,
    )
    week = RunWeekPosition(calendar=world.run_calendar, season_index=0, week=1)
    anchor = player_package_match_anchor(
        run_id=world.run_id, branch_id=world.branch_id, source_saved_head="saved-population",
        week=week, seed=7, canonical_source=source, projections=projections, input_context=context,
    )
    result = MatchEngine(DeterministicRng(7)).simulate(context, log_anchor_hash=anchor)
    match = PlayerPackageStandaloneMatch(
        run_id=world.run_id, branch_id=world.branch_id,
        match_id=context.match_id, command_id="play-synthetic-1",
        request_fingerprint=canonical_hash({"synthetic": True}),
        source_saved_head="saved-population", source_initial_world_fingerprint=world.fingerprint,
        week=week, seed=7, canonical_source=source, player_projections=projections,
        input_context=context, result=result, operator_label="synthetic-test", audit_reason="Focused runtime proof",
    )
    restored = PlayerPackageStandaloneMatch.model_validate_json(match.model_dump_json())
    assert restored.fingerprint == match.fingerprint
    verify_player_package_match(world, restored)
    assert restored.result.rally_log.events
    with pytest.raises(ValueError, match="deterministic replay"):
        verify_player_package_match(world, restored.model_copy(update={"seed": 8}))
    raw = json.loads(match.model_dump_json())
    raw["player_projections"][0]["canonical_attributes"][0][1] += 1
    with pytest.raises(ValueError, match="projections differ"):
        PlayerPackageStandaloneMatch.model_validate_json(json.dumps(raw))
    raw = json.loads(match.model_dump_json())
    raw["canonical_source"]["records"][0]["attributes"][0][1] += 1
    with pytest.raises(ValueError, match="authored 57"):
        PlayerPackageStandaloneMatch.model_validate_json(json.dumps(raw))
