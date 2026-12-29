"""Synthetic nomination checks through native v6/v7 with the same package compiler."""
from collections import Counter
import json

import pytest

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.domain.tournaments.ordinary_knockout_template import project_full_field_qualification_seed_plan

from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import CONCRETE_AVAILABILITY
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    ReviewedInitialMainWildCards, ReviewedInitialWildCardFieldPositions,
)
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeNominationReview, compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, PADDED, SHAPES, SMALL, _audit_saved_evidence, _create, _entry, _inspect, _play, _request, _selection,
    _source, format_template,
)

pytestmark = pytest.mark.pr_critical
OPEN28 = SHAPES[0]
OPEN32 = (32, 25, 3, 4, 4, 8, 4, 32, 4)


def test_saved_draw_without_main_nomination_rejects_unreviewed_reserves():
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.native_entry_portfolio import _verify_draw_nominations

    spec = SimpleNamespace(initial_main_wild_cards=None, initial_qualification_wild_cards=None)
    binding = SimpleNamespace(draw_input=SimpleNamespace(
        wild_card_authority_fingerprint=None, qualification_wild_card_authority_fingerprint=None,
    ))
    receipt = SimpleNamespace(result={})
    assert _verify_draw_nominations(spec, binding, receipt, "draw") == (None, None)
    for result in (
        {"initial_wild_card_authority": None}, {"initial_wild_card_authority": {}},
        {"initial_rwc_available_player_ids": None}, {"initial_rwc_available_player_ids": ["extra"]},
    ):
        receipt.result = result
        with pytest.raises(G2IntegrityError, match="no reviewed WC/RWC configuration"):
            _verify_draw_nominations(spec, binding, receipt, "draw")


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


def _draw_with_reserves(tour, shape, *, template_seeds=False, q_slots=2, stage="draw"):
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == stage
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    return _save_reviewed_draw(tour, result, shape, q_slots=q_slots, template_seeds=template_seeds)


def _save_reviewed_draw(tour, result, shape, *, q_slots=2, template_seeds=False):
    assert result["entry"]["outcome"] == "drawn"
    main = result["initial_wild_card_authority"]
    qualification = result["initial_qualification_wild_card_authority"]
    for allocation in (main, qualification):
        assert allocation["slots"][0]["source"] == "reserve_wc"
    assert qualification["slots"][0]["released_because_direct_acceptance"]
    actual_main = {slot["active_player_id"] for slot in main["slots"]}
    actual_q = {slot["active_player_id"] for slot in qualification["slots"]}
    assert len(actual_main) == shape[2] and len(actual_q) == q_slots
    assert not actual_main & actual_q
    assert len(qualification["direct_qualification_player_ids"]) == shape[3] * shape[4] - q_slots
    draw = result["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == shape[-2] - shape[0]
    assert len(draw["qualification_sections"]) == shape[3]
    assert {s["player_id"] for section in draw["qualification_sections"]
            for s in section["slots"] if s.get("entry_status") == "wild_card"} == actual_q
    saved = tour.save()
    row, = saved["state"]["editions"]
    frozen = row["canonical_binding"]["draw_input"]
    version = 14 if template_seeds else 13
    assert frozen["schema_version"] == f"tournament_draw_input_authority.v{version}"
    assert frozen["qualification_seed_count"] == (2 * shape[3] if template_seeds else shape[6])
    assert set(frozen["qualification_wild_card_player_ids"]) == actual_q
    return actual_main, actual_q, row["canonical_binding"], draw, saved


def _slots(plan):
    return {(r.section_ordinal, r.slot_index, r.seed_number, r.player_id) for r in plan.placements}


def _verify_candidate_witness(control, candidate, binding, draw):
    frozen = TournamentDrawInputAuthority.model_validate_json(json.dumps(binding["draw_input"]))
    assert len(frozen.qualification_player_ids) == 16
    format_before = control.editions[0].components.format_template
    assert len(frozen.qualification_wild_card_player_ids) == format_before.qualification_wild_cards

    def preview(request):
        item, = request.editions
        return project_full_field_qualification_seed_plan(
            template=item.components.format_template, edition=item.binding.format_ref,
            ranked_qualification_player_ids=frozen.qualification_player_ids,
            draw_seed=frozen.draw_seed,
        )

    classic = preview(control)
    native = {(section, slot["slot_index"], slot["seed_number"], slot["player_id"])
              for section, bracket in enumerate(draw["qualification_sections"], 1)
              for slot in bracket["slots"] if slot.get("seed_number") is not None}
    assert _slots(classic) == native
    assert classic.seed_count == 4
    proposed = preview(candidate)
    assert proposed == preview(candidate)
    assert proposed.seed_count == 8 and proposed.sporting_execution_ready is False
    assert proposed.edition.template_revision == 2
    assert proposed.ranked_qualification_field_fingerprint == classic.ranked_qualification_field_fingerprint
    assert native <= _slots(proposed)
    assert Counter(row.section_ordinal for row in proposed.placements) == {1: 2, 2: 2, 3: 2, 4: 2}
    for section in range(1, 5):
        placements = [row for row in proposed.placements if row.section_ordinal == section]
        assert {row.slot_index for row in placements} == {1, 4}
        assert sum(row.seed_number <= 4 for row in placements) == 1
    assert tuple(row.player_id for row in sorted(proposed.placements, key=lambda row: row.seed_number)) == (
        frozen.qualification_player_ids[:8]
    )

    # Both legacy boundaries independently refuse to adopt the proposed count.
    checksum = frozen.fingerprint
    revised = {"qualification_seed_count": 8, "qualification_seed_player_ids": frozen.qualification_player_ids[:8]}
    changed = frozen.model_copy(update=revised)
    with pytest.raises(ValueError, match="Qualification seed count differs from Master"):
        TournamentDrawInputAuthority.model_validate_json(changed.model_dump_json())
    with pytest.raises(ValueError, match="Qualification seed count must match the Master"):
        TournamentDrawAuthorityBuilder.build(
            draw_input=changed, command_id=frozen.committed_by_command_id, algorithm_version=draw["algorithm_version"],
        )
    assert frozen.fingerprint == checksum and frozen.qualification_seed_count == 4
    return {
        "proposed": candidate.editions[0].components.format_template.model_dump_json(),
        "baseline_fingerprint": classic.fingerprint,
        "proposed_fingerprint": proposed.fingerprint,
    }


@pytest.mark.parametrize("shape", [OPEN28, OPEN32], ids=("M28-Q16", "M32-Q16"))
def test_native_w52_qualification_seed_candidate_with_reviewed_wild_cards(tmp_path, shape):
    direct = shape[1]
    wc = {
        "main": _positions((1, direct+1, direct+2), (direct+3,)),
        "qualification": _positions((1, 15), (16,), (1,)), "count": 2,
    }
    request = _reviewed(shape, **wc)
    candidate = _reviewed(
        shape, **wc, revision=2, qualification_seed_policy="template-count.v1", qualification_seeds=8,
    )
    with pytest.raises(ValueError, match="Q_SEED_POLICY_RUNTIME_REQUIRED"):
        compile_native_template_package(candidate)
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        _entry(tour)
        main, qualification, binding, draw, drawn = _draw_with_reserves(tour, shape)
        drawn_head = drawn["saved_head_revision_id"]
        seed_review = _verify_candidate_witness(request, candidate, binding, draw)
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
    expected_matches = shape[0] + 16 - 4 - 1
    assert len(evidence["matches"]) == expected_matches
    assert all(row["rally_count"] > 0 for row in evidence["matches"])
    results = {row["player_id"]: row for row in evidence["results"]}
    assert len(results) == expected_matches + 1
    assert all(results[pid]["qualification_points"] > 0 for pid in qualification)
    assert all(results[pid]["main_points"] > 0 and not results[pid]["qualification_points"] for pid in main)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    _inspect(career, career.source, request, published, binding, seed_review=seed_review)
    if shape == OPEN28:
        branch = "q-seed-review-fork"
        career.fork(branch=branch, revision="q-seed-review-fork-root")
        with career.serve(branch=branch) as tour:
            tour.restore(drawn_head)
        with career.serve(branch=branch) as tour:
            restored = tour.view()
            row, = restored["state"]["editions"]
            assert row["canonical_binding"] == binding
        _audit_saved_evidence(career, branch, {
            "selection": request.model_dump_json(),
            "revision": restored["saved_head_revision_id"],
            "bindings": [binding],
            "matches": {},
            "seed_review": seed_review,
        })
        assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
        print("W52 M28 Q16 seed proposal stable on cold restored fork replay=1")
    print(f"W52 M{shape[0]} Q16 matches={expected_matches} MainWC=3 QWC=2 "
          f"classic_Qseeds=4 proposed_Qseeds=8 v13_refusals=2 replay=1")


@pytest.mark.parametrize("shape", [OPEN28, OPEN32], ids=("M28-Q16", "M32-Q16"))
def test_native_w52_qualification_seed_candidate_without_wild_cards(tmp_path, shape):
    main, direct, main_wild_cards, *qualification = shape
    shape = (main, direct + main_wild_cards, 0, *qualification)
    source = _source(CLOCK, shape)
    request = _request(_selection(source, shape))
    proposed = format_template(
        shape, revision=2, qualification_seed_policy="template-count.v1", qualification_seeds=8,
    )
    candidate = _request(_selection(source, shape, format_template=proposed))
    with pytest.raises(ValueError, match="Q_SEED_POLICY_RUNTIME_REQUIRED"):
        compile_native_template_package(candidate)

    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        _entry(tour)
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw"
        result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert result["entry"]["outcome"] == "drawn"
        assert "initial_wild_card_authority" not in result
        assert "initial_qualification_wild_card_authority" not in result
        saved = tour.save()
        row, = saved["state"]["editions"]
        binding = row["canonical_binding"]
        assert binding["draw_input"]["schema_version"] == "tournament_draw_input_authority.v3"
        seed_review = _verify_candidate_witness(request, candidate, binding, result["draw"])
    _audit_saved_evidence(career, career.source, {
        "selection": request.model_dump_json(),
        "revision": saved["saved_head_revision_id"],
        "bindings": [binding], "matches": {}, "seed_review": seed_review,
    })
    assert career.audit()["head"] == saved["saved_head_revision_id"]
    print(f"W52 M{main}/Q16 without WC authenticated Draw, four and eight seed plans, replay=1")


@pytest.mark.parametrize(("changes", "error"), [
    ({"revision": 1}, "SAVED_Q_SEED_NEW_REVISION_REQUIRED"),
    ({"main_seeds": 4}, "SAVED_Q_SEED_OTHER_FORMAT_CHANGE"),
    ({"qualification_seeds": 4}, "SAVED_Q_SEED_REQUIRES_DIFFERENT_AUTHORED_COUNT"),
])
def test_seed_comparison_rejects_relabelled_or_broader_template_changes(changes, error):
    from beta_engine.experiment_gen2.ordinary_template_seed_review import _check_seed_revision

    original = format_template(OPEN28, qualification_wild_cards=2)
    proposed = format_template(OPEN28, **{
        "qualification_wild_cards": 2, "revision": 2,
        "qualification_seed_policy": "template-count.v1", "qualification_seeds": 8, **changes,
    })
    with pytest.raises(ValueError, match=error):
        _check_seed_revision(original, proposed)
