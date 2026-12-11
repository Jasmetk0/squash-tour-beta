"""Player source semantics; these are pure parser tests, not runtime integration."""
from __future__ import annotations

from copy import deepcopy
import json

import pytest

from beta_engine.domain.player_packages import (
    BEHAVIOUR_TRAIT_NAMES,
    POTENTIAL_LABELS,
    PlayerDefinitionInspection,
    inspect_player_entity,
)
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.run_packages import PackageEntity, SourceReference

pytestmark = pytest.mark.pr_critical


def country_ref(code="TST", package="synthetic-world"):
    return {
        "source_package_id": package,
        "source_entity_id": code,
        "expected_entity_kind": "world.country.v1",
        "minimum_schema_version": 1,
    }


def player_payload():
    return {
        "time_basis": {
            "schema_version": "player_time_basis.v1",
            "weeks_per_year": 61,
            "season_start_year_week": 37,
        },
        "given_name": "Alex",
        "family_name": "Ukázkový",
        "nickname": None,
        "birth_year": 1980,
        "birth_year_week": 17,
        "origin_country_ref": country_ref(),
        "sporting_representation": {
            "kind": "Country", "country_ref": country_ref(), "reason_code": None,
        },
        "handedness": "right",
        "height_cm": 180,
        "weight_kg": 73.5,
        "play_style": "balanced",
        "archetype": "all_rounder",
        "baseline": {
            "as_of": {"year": 2000, "year_week": 37},
            "attributes": [[name, 100 + i % 5] for i, name in enumerate(CANONICAL_PLAYER_ATTRIBUTES)],
            "potential_label": "C-",
            "potential_ovr": 180,
            "development_timing": "Standard",
            "current_form": 100,
            "long_term_form_norm": 100,
            "match_sharpness": 100,
            "long_term_fatigue": 0,
            "lifecycle_status": "prospect",
            "behaviour_traits": {name: 0.5 for name in BEHAVIOUR_TRAIT_NAMES},
            "health_initialization": "fresh_without_imported_history",
        },
        "definition_provenance": {
            "synthetic": True,
            "origin": "manual",
            "evidence": ["Synthetic fixture; no real person or production package."],
        },
    }


def entity(payload=None, *, source_id="demo-player-001", references=None, valid=True):
    return PackageEntity(
        source_entity_id=source_id,
        entity_kind="player.definition.v1",
        entity_schema_version=1,
        scope="players",
        payload=player_payload() if payload is None else payload,
        references=(
            (SourceReference(**country_ref()),)
            if references is None else tuple(SourceReference(**ref) for ref in references)
        ),
        valid=valid,
    )


def set_value(payload, path, value):
    current = payload
    parts = path.split(".")
    for part in parts[:-1]:
        current = current[part]
    current[parts[-1]] = value


def codes(inspection):
    return {issue.code for issue in inspection.issues}


def test_complete_source_is_deterministic_and_does_not_mutate_or_allocate_runtime_state():
    source = entity()
    before = source.model_dump_json()
    result = inspect_player_entity(source)
    assert isinstance(result, PlayerDefinitionInspection)
    assert result.ready
    assert result.issues == result.missing_fields == ()
    assert result.normalized_payload == source.payload
    assert inspect_player_entity(source) == result
    assert source.model_dump_json() == before
    assert "player_id" not in result.normalized_payload
    assert type(result.normalized_payload["height_cm"]) is int
    # Completeness does not resolve the absent synthetic World or grant gameplay.
    assert result.normalized_payload["origin_country_ref"] == country_ref()


def test_attribute_order_is_canonicalized_without_changing_values_or_source():
    payload = player_payload()
    payload["baseline"]["attributes"].reverse()
    original = deepcopy(payload)
    result = inspect_player_entity(entity(payload))
    assert result.ready
    assert result.normalized_payload["baseline"]["attributes"] == player_payload()["baseline"]["attributes"]
    assert payload == original
    assert inspect_player_entity(entity(result.normalized_payload)).normalized_payload == result.normalized_payload


def test_equal_names_are_two_distinct_source_entities():
    first = entity(source_id="source-one")
    second = entity(source_id="source-two")
    assert first.source_entity_id != second.source_entity_id
    assert inspect_player_entity(first).ready
    assert inspect_player_entity(second).ready
    assert first.payload == second.payload


def test_empty_draft_is_valid_but_not_complete_and_adds_no_defaults():
    result = inspect_player_entity(entity({}, references=[]))
    assert not result.ready
    assert not result.issues
    assert result.normalized_payload == {}
    assert {"given_name", "time_basis", "baseline", "origin_country_ref"} <= set(result.missing_fields)


def test_absent_and_null_known_fields_remain_distinct_after_inspection():
    absent = player_payload()
    del absent["given_name"]
    explicit_null = deepcopy(absent)
    explicit_null["given_name"] = None
    left = inspect_player_entity(entity(absent))
    right = inspect_player_entity(entity(explicit_null))
    assert not left.ready and not right.ready
    assert left.missing_fields == right.missing_fields == ("given_name",)
    assert not left.issues and not right.issues
    assert "given_name" not in left.normalized_payload
    assert right.normalized_payload["given_name"] is None
    assert "given_name" not in json.loads(json.dumps(left.normalized_payload))


def test_partial_attributes_and_traits_are_draft_gaps_not_silently_filled_values():
    payload = player_payload()
    payload["baseline"]["attributes"] = [["Forehand", 0], ["Backhand", None]]
    del payload["baseline"]["behaviour_traits"]["resilience"]
    result = inspect_player_entity(entity(payload))
    assert not result.ready and not result.issues
    assert "baseline.attributes.Backhand" in result.missing_fields
    assert "baseline.attributes.Touch" in result.missing_fields
    assert "baseline.attributes.Forehand" not in result.missing_fields
    assert "baseline.behaviour_traits.resilience" in result.missing_fields
    assert result.normalized_payload["baseline"]["attributes"] == [["Forehand", 0], ["Backhand", None]]
    assert "resilience" not in result.normalized_payload["baseline"]["behaviour_traits"]


@pytest.mark.parametrize("path,value", [
    ("birth_year", True),
    ("birth_year", "1980"),
    ("birth_year_week", 17.0),
    ("birth_year_week", 0),
    ("time_basis.weeks_per_year", True),
    ("time_basis.weeks_per_year", 0),
    ("time_basis.weeks_per_year", "61"),
    ("time_basis.season_start_year_week", False),
    ("time_basis.schema_version", "player_time_basis.v999"),
    ("baseline.as_of.year", False),
    ("baseline.as_of.year_week", 37.0),
    ("baseline.potential_ovr", True),
    ("baseline.potential_ovr", 201),
    ("baseline.current_form", -1),
    ("baseline.long_term_form_norm", 201),
    ("baseline.match_sharpness", 101),
    ("baseline.long_term_fatigue", "0"),
    ("baseline.development_timing", "Ultra Early"),
    ("baseline.potential_label", "S++"),
    ("baseline.health_initialization", "injured"),
    ("baseline.lifecycle_status", "retired"),
    ("handedness", "unknown"),
    ("given_name", " \t "),
    ("height_cm", True),
    ("height_cm", 0),
    ("height_cm", "180"),
    ("weight_kg", float("inf")),
    ("baseline.behaviour_traits.ambition", True),
    ("baseline.behaviour_traits.ambition", "0.5"),
    ("baseline.behaviour_traits.ambition", -0.01),
    ("baseline.behaviour_traits.ambition", 1.01),
    ("baseline.behaviour_traits.ambition", float("nan")),
])
def test_bad_present_values_are_errors_not_repairable_missing_data(path, value):
    payload = player_payload()
    set_value(payload, path, value)
    result = inspect_player_entity(entity(payload, valid=True))
    assert not result.ready
    assert result.normalized_payload is None
    assert result.issues
    assert any(issue.path == path or issue.path.startswith(path + ".") for issue in result.issues)


@pytest.mark.parametrize("value", [True, False, 100.0, "100", -1, 201])
def test_every_attribute_value_requires_an_exact_integer_in_zero_to_200(value):
    payload = player_payload()
    payload["baseline"]["attributes"][0][1] = value
    result = inspect_player_entity(entity(payload))
    assert not result.ready and result.issues
    assert any(issue.path.startswith("baseline.attributes") for issue in result.issues)


@pytest.mark.parametrize("entries,expected_code", [
    ([["Forehand", 10], ["Forehand", 20]], "duplicate_attribute"),
    ([["Not a real attribute", 10]], "unknown_attribute"),
    ([["forehand", 10]], "unknown_attribute"),
])
def test_duplicate_or_unknown_attribute_names_are_errors(entries, expected_code):
    payload = player_payload()
    payload["baseline"]["attributes"] = entries
    result = inspect_player_entity(entity(payload))
    assert result.normalized_payload is None and not result.ready
    assert expected_code in codes(result)


@pytest.mark.parametrize("attributes", [
    {"Forehand": 100}, [["Forehand"]], [["Forehand", 100, 200]], ["Forehand"],
])
def test_malformed_attribute_containers_cannot_be_promoted(attributes):
    payload = player_payload()
    payload["baseline"]["attributes"] = attributes
    result = inspect_player_entity(entity(payload))
    assert result.issues and result.normalized_payload is None


@pytest.mark.parametrize("width,offset,birth_week", [(52, 1, 52), (52, 35, 1), (61, 37, 61), (80, 80, 80)])
def test_source_calendar_accepts_its_own_dates_without_converting_them(width, offset, birth_week):
    payload = player_payload()
    payload["time_basis"].update(weeks_per_year=width, season_start_year_week=offset)
    payload["birth_year"] = -20
    payload["birth_year_week"] = birth_week
    payload["baseline"]["as_of"] = {"year": 0, "year_week": offset}
    result = inspect_player_entity(entity(payload))
    assert result.ready
    assert result.normalized_payload["birth_year"] == -20
    assert result.normalized_payload["birth_year_week"] == birth_week
    assert result.normalized_payload["baseline"]["attributes"] == payload["baseline"]["attributes"]


@pytest.mark.parametrize("path", ["birth_year_week", "time_basis.season_start_year_week", "baseline.as_of.year_week"])
def test_w61_week_cannot_be_smuggled_into_w52_or_clamped(path):
    payload = player_payload()
    payload["time_basis"].update(weeks_per_year=52, season_start_year_week=1)
    set_value(payload, path, 61)
    original = deepcopy(payload)
    result = inspect_player_entity(entity(payload))
    assert "week_out_of_range" in codes(result)
    assert any(issue.path == path for issue in result.issues)
    assert payload == original and result.normalized_payload is None


@pytest.mark.parametrize("birth", [(2001, 1), (2000, 38)])
def test_birth_later_than_baseline_is_contradictory(birth):
    payload = player_payload()
    payload.update(birth_year=birth[0], birth_year_week=birth[1])
    result = inspect_player_entity(entity(payload))
    assert "birth_after_baseline" in codes(result)
    assert not result.ready


def test_fifteenth_birthday_at_baseline_is_complete_source_not_runtime_admission():
    payload = player_payload()
    payload.update(birth_year=1985, birth_year_week=37)
    result = inspect_player_entity(entity(payload))
    # The target-specific initial-roster/birth boundary remains a later authority.
    assert result.ready
    assert result.normalized_payload["birth_year_week"] == 37


def test_origin_and_sporting_country_are_independent_exact_source_references():
    payload = player_payload()
    represented = country_ref("REP", "second-synthetic-world")
    payload["sporting_representation"]["country_ref"] = represented
    result = inspect_player_entity(entity(payload, references=[country_ref(), represented]))
    assert result.ready
    assert result.normalized_payload["origin_country_ref"] != result.normalized_payload["sporting_representation"]["country_ref"]


@pytest.mark.parametrize("references", [
    [], [country_ref("OTHER")], [country_ref(), country_ref("OTHER")], [country_ref(), country_ref()],
])
def test_declared_references_must_match_roles_exactly_without_duplicates(references):
    result = inspect_player_entity(entity(references=references))
    assert not result.ready and result.issues
    assert codes(result) & {"reference_declarations_mismatch", "duplicate_reference"}


@pytest.mark.parametrize("change", [
    {"source_entity_id": "bad/id"},
    {"expected_entity_kind": "calendar.event.v1"},
    {"minimum_schema_version": 0},
    {"minimum_schema_version": True},
])
def test_country_reference_shape_is_strict(change):
    payload = player_payload()
    payload["origin_country_ref"].update(change)
    result = inspect_player_entity(entity(payload))
    assert result.issues and not result.ready
    assert any(issue.path.startswith("origin_country_ref") for issue in result.issues)


@pytest.mark.parametrize("kind", ["World", "FAX Neutral"])
def test_non_country_representation_preserves_reason_without_inventing_country(kind):
    payload = player_payload()
    payload["sporting_representation"] = {
        "kind": kind, "country_ref": None, "reason_code": "synthetic_authored_reason",
    }
    result = inspect_player_entity(entity(payload))
    assert result.ready  # source completeness, NOT a runtime capability grant
    assert result.normalized_payload["sporting_representation"]["country_ref"] is None
    del payload["sporting_representation"]["reason_code"]
    incomplete = inspect_player_entity(entity(payload))
    assert not incomplete.issues and not incomplete.ready
    assert incomplete.missing_fields == ("sporting_representation.reason_code",)


@pytest.mark.parametrize("kind", ["World", "FAX Neutral"])
def test_non_country_representation_cannot_hide_a_country_reference(kind):
    payload = player_payload()
    payload["sporting_representation"].update(kind=kind, reason_code="synthetic")
    result = inspect_player_entity(entity(payload))
    assert "representation_country_conflict" in codes(result)


@pytest.mark.parametrize("label", POTENTIAL_LABELS)
def test_all_24_potential_labels_are_supported_without_a_hard_mapping(label):
    payload = player_payload()
    payload["baseline"]["potential_label"] = label
    payload["baseline"]["potential_ovr"] = 0
    payload["baseline"]["attributes"] = [[name, 200] for name in CANONICAL_PLAYER_ATTRIBUTES]
    result = inspect_player_entity(entity(payload))
    assert result.ready
    assert result.normalized_payload["baseline"]["potential_label"] == label
    assert result.normalized_payload["baseline"]["potential_ovr"] == 0


@pytest.mark.parametrize("status", ["prospect", "tour_player"])
def test_lifecycle_is_only_an_explicit_initial_premise(status):
    payload = player_payload()
    payload["baseline"]["lifecycle_status"] = status
    result = inspect_player_entity(entity(payload))
    assert result.ready
    assert result.normalized_payload["baseline"]["lifecycle_status"] == status
    assert "tour_entry_week" not in result.normalized_payload["baseline"]


@pytest.mark.parametrize("path,value", [
    ("player_id", "foreign-run-player"),
    ("ranking_points", 1500),
    ("baseline.matches", []),
    ("baseline.hidden_future_potential", 200),
    ("baseline.behaviour_traits.ai_override", 1),
])
def test_runtime_or_unknown_fields_are_rejected_even_when_client_marks_valid(path, value):
    payload = player_payload()
    set_value(payload, path, value)
    result = inspect_player_entity(entity(payload, valid=True))
    assert not result.ready
    assert "extra_forbidden" in codes(result)


@pytest.mark.parametrize("metadata", [
    {"value": float("inf")}, {"value": object()}, {1: "not a JSON key"}, {"value": {1, 2}},
])
def test_provenance_is_inert_finite_json_only(metadata):
    payload = player_payload()
    payload["definition_provenance"] = metadata
    result = inspect_player_entity(entity(payload))
    assert result.issues and not result.ready


def test_optional_nickname_can_be_absent_and_unknowns_are_not_zero():
    payload = player_payload()
    del payload["nickname"]
    payload["baseline"]["current_form"] = 0
    payload["baseline"]["behaviour_traits"]["ambition"] = 0
    result = inspect_player_entity(entity(payload))
    assert result.ready
    assert "nickname" not in result.normalized_payload
    assert result.normalized_payload["baseline"]["current_form"] == 0
    assert result.normalized_payload["baseline"]["behaviour_traits"]["ambition"] == 0


@pytest.mark.parametrize("change,code", [
    ({"entity_kind": "other.kind"}, "player_entity_kind"),
    ({"entity_schema_version": 2}, "player_entity_schema"),
    ({"entity_schema_version": True}, "player_entity_schema"),
    ({"scope": "countries"}, "player_scope"),
    ({"valid": False}, "player_marked_invalid"),
])
def test_entity_envelope_is_not_trusted(change, code):
    result = inspect_player_entity(entity().model_copy(update=change))
    assert not result.ready
    assert code in codes(result)
