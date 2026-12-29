"""Opt-in bounded reserves through the existing reviewed Q-WC edition on W52."""
import json

import pytest
from pydantic import ValidationError

from beta_engine.experiment_gen2.native_initial_wild_cards import FIELD_POSITION_SOURCE_POLICY_V2
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeNominationReview,
    NativeTemplateUnsupported,
    compile_native_template_package,
    verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_package import EVENT, SMALL, _create, _entry, _inspect, _play
from tests.api.test_gen2_ordinary_template_wild_cards import OPEN28, _positions, _reviewed, _save_reviewed_draw
from tests.api.test_gen2_wc_reserve_authority_v2_e2e import _preview_and_execute_draw

pytestmark = pytest.mark.pr_critical
VERSION = "reviewed_initial_wc_field_positions.v2"


def _bounded(nominees, reserves, unavailable=(), *, limit=2):
    raw = _positions(nominees, reserves, unavailable).model_dump()
    return {**raw, "schema_version": VERSION, "max_reserve_count": limit}


def _request(*, limit=2):
    direct = OPEN28[1]
    return _reviewed(
        OPEN28, count=2,
        main=_bounded((1, direct+1, direct+2), (1000, direct+3), limit=limit),
        qualification=_bounded((1, 15), (16, 1000), (1,)),
    )


@pytest.mark.parametrize("lane", ["main", "qualification"])
def test_bounded_reserves_need_an_explicit_policy_version(lane):
    config = _bounded((1,), (2, 3))
    parsed = NativeNominationReview.model_validate_json(json.dumps({lane: config}))
    assert getattr(parsed, lane).schema_version == VERSION
    config.pop("schema_version")
    with pytest.raises(ValidationError, match="NATIVE_WC_RESERVE_POLICY_REQUIRED"):
        NativeNominationReview.model_validate_json(json.dumps({lane: config}))
    config["schema_version"] = "reviewed_initial_wc_field_positions.v1"
    with pytest.raises(ValidationError):
        NativeNominationReview.model_validate_json(json.dumps({lane: config}))


def test_reserve_cap_pinned_and_other_authorities_unchanged():
    doc = compile_native_template_package(_request())
    assert doc.entities[0].entity_schema_version == 7
    with pytest.raises(ValueError, match="TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(_request(limit=1), doc)
    q = _bounded((7, 8), (9, 10))
    q_only = _reviewed(SMALL, count=2, qualification=q)
    assert compile_native_template_package(q_only).entities[0].entity_schema_version == 7
    seeded = _reviewed(SMALL, count=2, qualification=q, revision=2, qualification_seed_policy="template-count.v2")
    main_only = _reviewed(OPEN28, main=_bounded((1, 2, 3), (4, 5)))
    for unsupported in (seeded, main_only):
        with pytest.raises(NativeTemplateUnsupported, match="NATIVE_WC_RESERVES_V2_REQUIRE_REVIEWED_V7"):
            compile_native_template_package(unsupported)


def _check_reserves(impact, executed):
    for lane, position, key in (
        ("main", OPEN28[1]+3, "initial_wild_card_authority"),
        ("qualification", 16, "initial_qualification_wild_card_authority"),
    ):
        evidence = f"initial_{lane}_wc_reserve_evidence"
        proof = executed[evidence]
        assert impact[evidence] == proof
        assert proof["lane"] == lane and proof["policy_version"] == VERSION
        assert proof["max_reserve_count"] == proof["candidate_reserve_count"] == 2
        assert proof["shortfall_count"] == proof["materialized_reserve_count"] == 1
        assert proof["materialized_reserve_positions"] == [position]
        authority = executed[key]
        if lane == "main":
            assert authority["selection_policy_id"] == FIELD_POSITION_SOURCE_POLICY_V2
        assert proof["materialized_reserve_player_ids"] == [authority["slots"][0]["active_player_id"]]


def test_w52_bounded_reserves_draw_publish_reopen_replay(tmp_path):
    request = _request()
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=96)
    with career.serve() as tour:
        _entry(tour)
        _, impact, executed = _preview_and_execute_draw(tour)
        _check_reserves(impact, executed)
        main, qualification, binding, _, drawn = _save_reviewed_draw(tour, executed, OPEN28)
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == drawn["tour_fingerprint"]
        for label, rounds in (("q", schedule.qualification), ("main", schedule.main)):
            tour.step("transition", "open-" + label)
            tour.save()
            _play(tour, rounds)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    evidence = published["edition_evidence"][EVENT]
    results = {r["player_id"]: r for r in evidence["results"]}
    assert len(evidence["matches"]) == 39
    assert len(results) == 40
    assert all(results[p]["qualification_points"] > 0 for p in qualification)
    assert all(results[p]["main_points"] > 0 and not results[p]["qualification_points"] for p in main)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    _inspect(career, career.source, request, published, binding)
