"""Synthetic nomination checks through native v6/v7 with the same package compiler."""
import pytest

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    ReviewedInitialMainWildCards, ReviewedInitialWildCardFieldPositions,
)
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeNominationReview, compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, PADDED, SHAPES, SMALL, _create, _entry, _inspect, _play, _request, _selection,
    _source, format_template,
)

pytestmark = pytest.mark.pr_critical
OPEN28 = SHAPES[0]
OPEN32 = (32, 25, 3, 4, 4, 8, 4, 32, 4)


def _positions(nominees, reserve=(), unavailable=()):
    return ReviewedInitialWildCardFieldPositions(
        nominees=nominees, reserve_order=reserve, explicitly_unavailable=unavailable,
        operator_label="Synthetic fixture", audit_reason="Frozen application positions",
    )


def _identities():
    return ReviewedInitialMainWildCards(
        nominees=("wc-a", "wc-b", "wc-c"), explicitly_available=("wc-a", "wc-b", "wc-c"),
        operator_label="Synthetic fixture", audit_reason="Explicit nominees for compilation only",
    )


def _reviewed(shape, *, main=None, qualification=None, count=0, **changes):
    fmt = format_template(shape, qualification_wild_cards=count, **changes)
    item = _selection(_source(CLOCK, shape), shape, format_template=fmt)
    review = NativeNominationReview(main=main, qualification=qualification)
    request = _request(item.model_copy(update={"nominations": review}))
    return request.model_copy(update={"availability_policy": CONCRETE_AVAILABILITY})


@pytest.mark.parametrize("shape", [OPEN28, OPEN32])
def test_review_does_not_override_authored_seed_policy(shape):
    request = _reviewed(
        shape, main=_identities(), qualification=_positions((15, 16)), count=2,
        qualification_seed_policy="template-count.v1", qualification_seeds=8,
    )
    with pytest.raises(ValueError, match="Q_SEED_POLICY_RUNTIME_REQUIRED"):
        compile_native_template_package(request)


@pytest.mark.parametrize("shape", [OPEN28, OPEN32])
def test_main_only_preserves_the_native_v6_authority(shape):
    doc = compile_native_template_package(_reviewed(shape, main=_identities()))
    assert doc.entities[0].entity_schema_version == 6
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert spec.wild_card_slots == 3
    assert spec.initial_main_wild_cards == _identities()
    assert spec.initial_qualification_wild_cards is None


def test_q_only_uses_v7_and_pins_review_order():
    request = _reviewed(SMALL, qualification=_positions((7, 8)), count=2)
    doc = compile_native_template_package(request)
    assert doc.entities[0].entity_schema_version == 7
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert spec.initial_main_wild_cards is None
    assert spec.initial_qualification_wild_cards == _positions((7, 8))
    changed = _reviewed(SMALL, qualification=_positions((8, 7)), count=2)
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(changed, doc)


@pytest.mark.parametrize(("shape", "count", "main", "qualification", "error"), [
    (SMALL, 1, None, None, "Q_WC_REVIEW_REQUIRED"),
    (SMALL, 0, None, _positions((8,)), "Q_WC_REVIEW_REQUIRED"),
    (SMALL, 2, None, _positions((8,)), "Q_WC_REVIEW_REQUIRED"),
    (OPEN28, 1, _positions((1,)), _positions((16,)), "MAIN_WC_REVIEW_REQUIRED"),
    (OPEN28, 0, _positions((1, 2, 3)), None, "MAIN_ONLY_NEEDS_IDENTITY_REVIEW"),
    (PADDED, 1, None, _positions((6,)), "binary Q sections"),
])
def test_review_cannot_create_or_erase_places(shape, count, main, qualification, error):
    request = _reviewed(shape, main=main, qualification=qualification, count=count)
    with pytest.raises(ValueError, match=error):
        compile_native_template_package(request)


def _draw_with_reserves(tour):
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert result["entry"]["outcome"] == "drawn"
    main = result["initial_wild_card_authority"]
    qualification = result["initial_qualification_wild_card_authority"]
    for allocation in (main, qualification):
        assert allocation["slots"][0]["source"] == "reserve_wc"
    assert qualification["slots"][0]["released_because_direct_acceptance"]
    actual_main = {slot["active_player_id"] for slot in main["slots"]}
    actual_q = {slot["active_player_id"] for slot in qualification["slots"]}
    assert len(actual_main) == 3 and len(actual_q) == 2
    assert not actual_main & actual_q
    assert len(qualification["direct_qualification_player_ids"]) == 14
    draw = result["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == 4
    assert len(draw["qualification_sections"]) == 4
    assert {s["player_id"] for section in draw["qualification_sections"]
            for s in section["slots"] if s.get("entry_status") == "wild_card"} == actual_q
    saved = tour.save()
    row, = saved["state"]["editions"]
    frozen = row["canonical_binding"]["draw_input"]
    assert frozen["schema_version"] == "tournament_draw_input_authority.v13"
    assert frozen["qualification_seed_count"] == 4
    assert set(frozen["qualification_wild_card_player_ids"]) == actual_q
    return actual_main, actual_q, row["canonical_binding"]


def test_synthetic_w52_main28_q16_native_wc_reserves_and_restart(tmp_path):
    request = _reviewed(
        OPEN28, main=_positions((1, 22, 23), (24,)),
        qualification=_positions((1, 15), (16,), (1,)), count=2,
    )
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        _entry(tour)
        main, qualification, binding = _draw_with_reserves(tour)
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    evidence = published["edition_evidence"][EVENT]
    assert len(evidence["matches"]) == 39
    assert all(row["rally_count"] > 0 for row in evidence["matches"])
    results = {row["player_id"]: row for row in evidence["results"]}
    assert len(results) == 40
    assert all(results[pid]["qualification_points"] > 0 for pid in qualification)
    assert all(results[pid]["main_points"] > 0 and not results[pid]["qualification_points"] for pid in main)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    _inspect(career, career.source, request, published, binding)
    print("W52 M28 Q16 matches=39 MainWC=3 QWC=2 Qseeds=4 reserve=2 replay=1")
