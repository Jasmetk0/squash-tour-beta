"""Admission and immutable version checks for neutral padded Q/Main."""

from __future__ import annotations

import json

import pytest

from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_configured_qmain_topology,
)
from beta_engine.experiment_gen2.native_qmain import (
    ConfiguredNativeQMainSpec,
    PaddedNativeQMainSpec,
    _read_adoption,
)
from tests.support.gen2_native_qmain import PaddedCompositionCase

CASE = PaddedCompositionCase("synthetic-padded-admission")


def _payload():
    return CASE.category()["entities"][0]["payload"]


def test_padded_source_owns_explicit_capacity_sections_and_points():
    spec = PaddedNativeQMainSpec.model_validate_json(json.dumps(_payload()))
    source = spec.source_event()
    assert spec.shape.draw_input_schema == "tournament_draw_input_authority.v12"
    assert (source.main_draw_size, source.byes, source.seeds_count) == (13, 3, 4)
    shape = build_configured_qmain_topology(source)
    assert shape.main.bracket_capacity == 16 and shape.main.unplaced_byes == 3
    assert shape.main.direct_main_slots == 9
    assert [(q.source_entrant_count, q.bracket_capacity, q.unplaced_byes) for q in shape.qualification_sections] == [
        (3, 4, 1),
    ] * 4
    assert set(shape.ranked_point_stages) == spec.point_table.keys()
    assert shape.actual_match_count_if_fully_played == 20
    # Derived source geometry and its historical schema must agree exactly.
    bad = source.model_copy(update={"template_id": "native_gen2_configured_qmain_v1"})
    with pytest.raises(ValueError, match="Unsupported configured Q/Main geometry"):
        build_configured_qmain_topology(bad)
    for damage in ({"byes": 0}, {"seeds_count": 3}):
        with pytest.raises(ValueError, match="exact versioned source geometry"):
            build_configured_qmain_topology(source.model_copy(update=damage))


@pytest.mark.parametrize(("damage", "reason"), [
    ("unsupported-shape", "Unsupported configured Q/Main geometry"),
    ("false-seed-count", "seed count differs"),
    ("missing-main-round", "schedule must cover every round"),
    ("missing-bye-floor-stage", "exact descending Main and Qualification point tables"),
])
def test_padded_source_cannot_extend_geometry_or_omit_reviewed_rounds(damage, reason):
    inputs = _payload()
    match damage:
        case "unsupported-shape":
            inputs["geometry"]["qualification_entrants"] = 16
        case "false-seed-count":
            inputs["geometry"]["main_seed_count"] = 3
        case "missing-main-round":
            inputs["main_slots"].pop(0)
        case "missing-bye-floor-stage":
            del inputs["point_table"]["round_of_16"]
    with pytest.raises(ValueError, match=reason):
        PaddedNativeQMainSpec.model_validate_json(json.dumps(inputs))


def test_legacy_source_kind_and_adoption_cannot_silently_acquire_padded_geometry():
    inputs = _payload()
    with pytest.raises(ValueError, match="Unsupported configured Q/Main geometry"):
        ConfiguredNativeQMainSpec.model_validate_json(json.dumps({
            **inputs, "schema_version": "native_qmain_edition.v2",
        }))
    spec = PaddedNativeQMainSpec.model_validate_json(json.dumps(inputs))
    players = [f"p{i}" for i in range(21)]
    intent = {"schema_version": "native_qmain_adoption.v4", "edition_id": CASE.edition_id, "player_ids": players}
    assert _read_adoption(spec, intent).player_ids == tuple(players)
    with pytest.raises(ValueError):
        _read_adoption(spec, {**intent, "schema_version": "native_qmain_adoption.v2"})
    with pytest.raises(ValueError):
        _read_adoption(spec, {**intent, "player_ids": [*players, "foreign"]})
    with pytest.raises(ValueError, match="distinct owned professional players"):
        _read_adoption(spec, {**intent, "player_ids": [players[1], *players[1:]]})


def _read_pair(doc):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from beta_engine.experiment_gen2.native_creation import _read_edition_document

    package = CanonicalPackageDocument.model_validate_json(json.dumps(doc))
    clock = RunCalendar.from_metadata(doc["entities"][0]["payload"]["week"]["calendar"])
    return _read_edition_document(package.entities, clock, package.explicit_scope)


def test_padded_pair_has_two_exact_members_and_separately_reviewed_scope():
    from beta_engine.experiment_gen2.native_qmain import NativeQMainPaddedPair
    from tests.support.gen2_native_qmain import PaddedPairCase

    case = PaddedPairCase("synthetic-exact-pair")
    doc = case.category()
    pair = _read_pair(doc)
    assert isinstance(pair, NativeQMainPaddedPair)
    assert pair.population == 42 and pair.review_week.week == 2
    assert tuple(spec.edition_id for spec in pair.editions) == case.edition_ids
    assert pair.editions[0].fingerprint != pair.editions[1].fingerprint
    for entity in doc["entities"]:
        entity["scope"] = "native_qmain_edition"
    doc["explicit_scope"] = ["native_qmain_edition"]
    with pytest.raises(ValueError, match="two configured same-week W52 4/4/1 Editions"):
        _read_pair(doc)


@pytest.mark.parametrize(("damage", "reason"), [
    ("partial", "padded Q/Main Package requires exactly two owned Editions"),
    ("plan-slot-shift", "exactly matching play and review weeks/slots"),
    ("wrong-clock", "two configured same-week W52 13/12/4 Editions"),
])
def test_padded_pair_does_not_widen_shape_clock_or_matching_slots(damage, reason):
    from tests.support.gen2_native_qmain import PaddedPairCase

    case = PaddedPairCase("synthetic-invalid-pair", width=61 if damage == "wrong-clock" else 52)
    doc = case.category()
    if damage == "partial":
        doc["entities"].pop()
    if damage == "plan-slot-shift":
        doc["entities"][-1]["payload"]["main_slots"][-1] += 1
    with pytest.raises(ValueError, match=reason):
        _read_pair(doc)
