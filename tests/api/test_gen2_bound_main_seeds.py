"""Synthetic complete knockout fields with reduced, edition-bound Main tiers."""
import json

import pytest

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_full_fields import FULL128, _published, _with_reserve
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, _audit_saved_evidence, _check_lineages, _create, _entry, _play, format_template,
)
from tests.api.test_gen2_ordinary_template_seed_execution import _resolve_draw
from tests.api.test_gen2_ordinary_template_wild_cards import _reviewed


def _request_with_tiers(shape, count, *, revision=2, explicit=True):
    main, direct, wc, sections, width, _, seeds, *_ = shape
    q_wc = wc
    return _reviewed(
        shape, main=_with_reserve(direct + 1, wc),
        qualification=_with_reserve(sections * width - q_wc + 1, q_wc, qualification=True),
        count=q_wc, revision=revision, qualification_seed_policy="template-count.v2",
        qualification_seeds=seeds, main_seeds=count,
        main_seed_policy="template-count.v1" if explicit else None,
    )


def _spec(request):
    doc = compile_native_template_package(request)
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    return doc, spec


@pytest.mark.pr_critical
def test_main_tiers_need_the_selected_revision_and_edition():
    request = _request_with_tiers(FULL128, 16)
    doc, spec = _spec(request)
    assert spec.source_event().seeds_count == 16
    rule = spec.qualification_seed_rule
    assert rule.format_fingerprint == request.editions[0].components.format_template.fingerprint
    with pytest.raises(ValueError, match="MAIN_SEED_SELECTION_MISMATCH"):
        rule.model_copy(update={"edition_id": "unrelated"}).main_count(32, entrants=128, wild_cards=8)
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(_request_with_tiers(FULL128, 16, revision=3), doc)
    with pytest.raises(ValueError, match="MAIN_SEED_POLICY_RUNTIME_REQUIRED"):
        _spec(_request_with_tiers(FULL128, 16, explicit=False))
    _, default = _spec(_request_with_tiers(FULL128, 32, explicit=False))
    assert default.source_event().seeds_count == 32
    assert "main_binding" not in default.qualification_seed_rule.model_dump()
    assert "main_seed_policy" not in format_template(FULL128).model_dump()


@pytest.mark.pr_critical
def test_bound_seed_rule_rejects_a_second_source_after_checking_q_fill():
    _, spec = _spec(_request_with_tiers(FULL128, 16))
    geometry = spec.geometry.model_copy(update={"main_seed_count": 32})
    duplicate = spec.model_copy(update={"geometry": geometry})
    with pytest.raises(ValueError, match="MAIN_SEED_DUPLICATE_SOURCE"):
        duplicate.check_reviewed_qualification_wild_cards()

    # With both conflicts present the live direct-field check must still run first.
    rule = spec.qualification_seed_rule.model_copy(update={"qualification_fill_policy": "initial-byes.v1"})
    both = duplicate.model_copy(update={"qualification_seed_rule": rule})
    with pytest.raises(ValueError, match="Q_BYES_REQUIRE_LIVE_DIRECT_FIELD"):
        both.check_reviewed_qualification_wild_cards()


@pytest.mark.pr_critical
@pytest.mark.parametrize("count", (0, 1, 3, 31, 32, 64))
def test_reduced_tiers_must_be_complete(count):
    with pytest.raises(ValueError, match="MAIN_SEED_REDUCED_TIERS_REQUIRED"):
        _request_with_tiers(FULL128, count)


@pytest.mark.pr_critical
def test_smallest_complete_main_tier_still_requires_full_revision():
    tiers = dict(main_seeds=2, main_seed_policy="template-count.v1", qualification_seed_policy="template-count.v2")
    assert format_template(FULL128, revision=2, **tiers).main_seeds == 2
    with pytest.raises(ValueError, match="MAIN_SEED_FULL_REVISION_REQUIRED"):
        format_template(FULL128, revision=1, **tiers)


def _assert_main_tiers(binding, draw, count):
    frozen = TournamentDrawInputAuthority.model_validate_json(json.dumps(binding["draw_input"]))
    assert frozen.main_seed_count == count
    slots = {s["seed_number"]: s["player_id"] for s in draw["main"]["slots"] if s.get("seed_number")}
    assert slots == dict(enumerate(frozen.main_seed_player_ids, 1))
    rule = frozen.qualification_seed_rule
    for changes in (
        {"main_seed_count": count * 2},
        {"qualification_seed_rule": rule.model_copy(update={"main_binding": None})},
        {"qualification_seed_rule": rule.model_copy(update={"format_fingerprint": "0"*64})},
    ):
        invalid = frozen.model_copy(update=changes)
        with pytest.raises(ValueError):
            TournamentDrawInputAuthority.model_validate_json(invalid.model_dump_json())
        with pytest.raises(ValueError):
            TournamentDrawAuthorityBuilder.build(draw_input=invalid, command_id="tampered")


def _four_dates(request, shape):
    """Main keeps the original policy. Q and each seed list use later publications."""
    from tests.api.test_gen2_ordinary_template_package import _selection
    from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, period, timeline
    from tests.api.test_gen2_phase_publications import phase_request
    from tests.api.test_gen2_publication_timeline import change, plan

    original, = request.editions
    source = phase_request().editions[-1]
    timing = source.components.timing_template
    policy = source.phase_policy.model_copy(update={
        "schema_version": "phase_rankings.v2", "revision": 2, "lucky_loser_reference": "qualification_entry",
    })
    item = _selection(original.source, shape, format_template=original.components.format_template,
                      timing_template=timing)
    item = item.model_copy(update={"phase_policy": policy, "nominations": original.nominations})
    play = item.source.schedule.qualification[0].week.ordinal
    switch = change(CLOCK, play - 3, 5)
    references = timeline(period(CLOCK, 0, play - 4, LIVE), period(CLOCK, play - 3, play, switch.ranking))
    return request.model_copy(update={
        "editions": (item,), "ranking_timeline": plan(switch), "entry_ranking": references,
    })


@pytest.mark.pr_critical
def test_split_dates_check_the_policy_at_each_publication():
    from tests.api.test_gen2_ordinary_template_ranking_periods import LIVE, period, timeline

    shape = (32, 24, 4, 4, 8, 8, 8, 32, 8)
    request = _four_dates(_request_with_tiers(shape, 4), shape)
    _spec(request)
    stale = timeline(period(CLOCK, 0, 9, LIVE))
    with pytest.raises(ValueError, match="ENTRY_RANKING_NATIVE_POLICY_UNSUPPORTED"):
        compile_native_template_package(request.model_copy(update={"entry_ranking": stale}))


@pytest.mark.smoke
@pytest.mark.parametrize("shape,count,players", [
    pytest.param((32, 24, 4, 4, 8, 8, 8, 32, 8), 4, 128, id="small"),
    pytest.param(FULL128, 16, 480, id="large"),
])
def test_reviewed_main_tiers_through_restart_and_replay(tmp_path, shape, count, players):
    request = _request_with_tiers(shape, count)
    if shape[0] == 32:
        request = _four_dates(request, shape)
    schedule = request.editions[0].source.schedule
    career = _create(tmp_path, request, players=players)
    with career.serve() as tour:
        _entry(tour)
        _, draw, drawn = _resolve_draw(tour, shape, shape[2])
        binding = drawn["state"]["editions"][0]["canonical_binding"]
        _assert_main_tiers(binding, draw, count)
        tour.step("transition", "open-q")
        tour.save()
        q = _play(tour, schedule.qualification)
        frozen = tour.view()
    _audit_saved_evidence(career, career.source, dict(
        selection=request.model_dump_json(), bindings=[], matches={}, template_seats=binding,
        revision=frozen["saved_head_revision_id"],
    ))
    with career.serve() as tour:
        assert tour.view()["tour_fingerprint"] == frozen["tour_fingerprint"]
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    rallies = _published(published, shape, q, main, binding)
    print("Main tiers", count, "matches", sum(map(len, q + main)), "rallies", rallies, flush=True)
    _check_lineages(career, drawn, published, request)
