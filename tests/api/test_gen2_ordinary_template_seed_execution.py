"""Opt-in Q layers through real Entry, both draws, Save, reopening and recovery."""
from functools import partial
import json

import pytest

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TEMPLATE_DRAW, TournamentDrawInputAuthority
from beta_engine.domain.tournaments.ordinary_knockout_template import project_full_field_qualification_seed_plan
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import (
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_ordinary_template_full_fields import _published, _with_reserve
from tests.api.test_gen2_ordinary_template_l5_bulletin import _entry_after_notice, _with_notice
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, PADDED, _check_lineages, _create, _entry, _play, _request, _selection, _source,
    binding, format_template,
)
from tests.api.test_gen2_ordinary_template_wild_cards import (
    OPEN28, OPEN32, _draw_with_reserves, _reviewed, _slots,
)

pytestmark = pytest.mark.pr_critical


def _seeded(shape, with_wc=False, *, count=8, revision=2, q_slots=2):
    rule = dict(qualification_seed_policy="template-count.v2", qualification_seeds=count, revision=revision)
    main, direct, wc, *rest = shape
    if with_wc:
        q_size = shape[3] * shape[4]
        return _reviewed(
            shape, main=_with_reserve(direct + 1, wc),
            qualification=_with_reserve(q_size - q_slots + 1, q_slots, qualification=True),
            count=q_slots, **rule,
        )
    clean = (main, direct + wc, 0, *rest)
    return _request(_selection(_source(CLOCK, clean), clean, format_template=format_template(clean, **rule)))


@pytest.mark.parametrize("main,sections,physical,seeds", [
    (32, 6, 32, 8), (48, 4, 64, 16), (48, 6, 64, 16),
    (56, 7, 64, 16), (96, 12, 128, 32),
])
def test_other_screened_binary_shapes_compile_without_inventing_admission_rules(main, sections, physical, seeds):
    # Synthetic direct-only controls check the shared geometry, not historical WC counts.
    shape = (main, main - sections, 0, sections, 4, seeds, sections, physical, 4)
    request = _seeded(shape, count=2*sections)
    doc = compile_native_template_package(request)
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert spec.qualification_seed_rule.seed_count == 2*sections
    assert spec.geometry.main_capacity == physical
    assert spec.geometry.qualification_entrants == 4*sections


@pytest.mark.parametrize("shape,count", [(OPEN28, 5), (OPEN32, 12), (PADDED, 2)])
def test_incomplete_overprotected_and_padded_layers_fail_closed(shape, count):
    with pytest.raises(ValueError, match="Q_SEED_"):
        compile_native_template_package(_seeded(shape, count=count))


@pytest.mark.parametrize("with_wc", [False, True])
@pytest.mark.parametrize("count", [4, 8])
def test_authored_seed_rule_is_pinned_before_draw(with_wc, count):
    request = _seeded(OPEN28, with_wc, count=count)
    doc = compile_native_template_package(request)
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert spec.qualification_seed_rule.seed_count == count
    assert spec.qualification_seed_rule.format_fingerprint == request.editions[0].components.format_template.fingerprint
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(_seeded(OPEN28, with_wc, count=count, revision=3), doc)


def _assert_frozen(request, saved, draw):
    row, = saved["state"]["editions"]
    item, = request.editions
    _assert_seed_binding(item, row["canonical_binding"], draw)


def _check_section_seeds(draw, total, expected, sections):
    actual = {(n, s["slot_index"], s["seed_number"], s["player_id"])
              for n, section in enumerate(draw["qualification_sections"], 1)
              for s in section["slots"] if s.get("seed_number") is not None}
    assert len(actual) == total and actual == _slots(expected)
    for n in range(1, sections + 1):
        seeds = {seed for section, _, seed, _ in actual if section == n}
        assert len(seeds) == 2 and n in seeds and sections < max(seeds) <= total


def _reject_seed_changes(raw, frozen, sections, total):
    for changes in (
        {"schema_version": "tournament_draw_input_authority.v3"},
        {"qualification_seed_rule": None},
        {"qualification_seed_count": sections, "qualification_seed_player_ids": frozen.qualification_player_ids[:sections]},
        {"qualification_seed_player_ids": frozen.qualification_player_ids[1:total+1]},
        {"qualification_player_ids": frozen.qualification_player_ids[:-1]},
    ):
        with pytest.raises(ValueError):
            TournamentDrawInputAuthority.model_validate_json(json.dumps({**raw, **changes}))
        with pytest.raises(ValueError):
            TournamentDrawAuthorityBuilder.build(draw_input=frozen.model_copy(update=changes), command_id="tamper")
    with pytest.raises(ValueError):
        TournamentDrawAuthorityBuilder.build(
            draw_input=frozen, command_id="downgrade", algorithm_version="protected_seed_shuffle.v1",
        )


def _assert_seed_binding(item, binding, draw):
    raw = binding["draw_input"]
    frozen = TournamentDrawInputAuthority.model_validate_json(json.dumps(raw))
    fmt = item.components.format_template
    assert frozen.schema_version == TEMPLATE_DRAW
    assert frozen.qualification_seed_rule.format_fingerprint == fmt.fingerprint
    sections = len(fmt.qualification_sections)
    total = 2 * sections
    assert fmt.qualification_seeds == total
    assert frozen.qualification_seed_player_ids == frozen.qualification_player_ids[:total]
    expected = project_full_field_qualification_seed_plan(
        template=fmt, edition=item.binding.format_ref,
        ranked_qualification_player_ids=frozen.qualification_player_ids, draw_seed=frozen.draw_seed,
    )
    _check_section_seeds(draw, total, expected, sections)
    _reject_seed_changes(raw, frozen, sections, total)


def _resolve_draw(tour, shape, q_slots, *, stage="draw"):
    if q_slots:
        _, nominees, _, draw, saved = _draw_with_reserves(tour, shape, template_seeds=True, q_slots=q_slots, stage=stage)
        return nominees, draw, saved
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == stage
    result = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert result["entry"]["outcome"] == "drawn"
    assert "initial_qualification_wild_card_authority" not in result
    assert "initial_wild_card_authority" not in result
    return set(), result["draw"], tour.save()


@pytest.mark.parametrize("shape", [OPEN28, OPEN32], ids=["M28", "M32"])
@pytest.mark.parametrize("q_slots", [0, 2, 3], ids=["direct", "reserves", "three_wc"])
def test_full_qualification_executes_template_seed_layers(tmp_path, shape, q_slots):
    _play_seeded(tmp_path, shape, q_slots, players=96)


@pytest.mark.smoke
@pytest.mark.parametrize(("main_wc", "q_wc"), [
    pytest.param(8, 4, id="control"),
    pytest.param(5, 5, id="five_each"),
])
def test_large_field_two_layers_with_both_reserves(tmp_path, main_wc, q_wc):
    # Synthetic admission only. The existing shape has twelve Q places
    # for winners. A separate format revision protects two per section.
    shape = (96, 84 - main_wc, main_wc, 12, 4, 32, 12, 128, 4)
    _play_seeded(tmp_path, shape, q_slots=q_wc, players=288)


@pytest.mark.smoke
@pytest.mark.parametrize(("shape", "q_slots", "players"), [
    pytest.param((32, 26, 0, 6, 4, 8, 6, 32, 4), 0, 112, id="M32-Q24"),
    pytest.param((48, 40, 4, 4, 4, 16, 4, 64, 4), 2, 128, id="M48-Q16"),
    pytest.param((48, 42, 0, 6, 4, 16, 6, 64, 4), 0, 144, id="M48-Q24"),
    pytest.param((56, 45, 4, 7, 4, 16, 7, 64, 4), 4, 160, id="M56-Q28"),
])
def test_additional_seed_families_play_and_recover(tmp_path, shape, q_slots, players):
    # Q24 controls use direct admission only. An unknown historical WC
    # allocation stays unknown, independently of this synthetic seed test.
    _play_seeded(tmp_path, shape, q_slots, players=players)


def _play_seeded(tmp_path, shape, q_slots, *, players):
    seeds = 2 * shape[3]
    request = _seeded(shape, bool(q_slots), count=seeds, q_slots=q_slots)
    _exercise_seeded(tmp_path, shape, q_slots, request, players, _entry)


def _exercise_seeded(tmp_path, shape, q_slots, request, players, enter, *, notice_cuts=None):
    item, = request.editions
    schedule = item.source.schedule
    seeds = item.components.format_template.qualification_seeds
    career = _create(tmp_path, request, players=players)
    with career.serve() as tour:
        enter(tour)
        prior = item.opening_notice and item.opening_notice.schema_version.endswith(".v7")
        nominees, draw, drawn = _resolve_draw(tour, shape, q_slots, stage="adopt-draw" if prior else "draw")
        assert len(draw["main"]["bye_slot_indexes"]) == shape[-2] - shape[0]
        _assert_frozen(request, drawn, draw)
        if schedule.qualification[0].week.ordinal != 0:
            tour.step("transition", "open-q")
            tour.save()
        q = _play(tour, schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    evidence = published["edition_evidence"][EVENT]
    matches = evidence["matches"]
    binding = drawn["state"]["editions"][0]["canonical_binding"]
    inputs = binding["draw_input"]
    assert len(inputs["direct_main_player_ids"]) == shape[0] - shape[3] - (shape[2] if q_slots else 0)
    assert len(inputs.get("wild_card_player_ids", ())) == (shape[2] if q_slots else 0)
    assert set(inputs.get("qualification_wild_card_player_ids", ())) == nominees
    assert len(inputs["qualification_player_ids"]) == shape[3] * shape[4]
    rallies = _published(published, shape, q, main, binding)
    assert [len(group) for group in q] == [2 * shape[3], shape[3]]
    assert len(matches) == shape[0] + shape[3] * (shape[4] - 1) - 1
    results = {row["player_id"]: row for row in evidence["results"]}
    assert len(results) == len(matches) + 1
    assert all(results[pid]["qualification_points"] > 0 for pid in nominees)
    _check_lineages(career, drawn, published, request, notice_cuts=notice_cuts)
    print(f"W52 M{shape[0]} Q{shape[3]*shape[4]} seeds={seeds} QWC={len(nominees)} "
          f"play=W{schedule.qualification[0].week.week} "
          f"matches={len(matches)} rallies={rallies} "
          "cold=2 replay=2 restore=2 fork=1", flush=True)
    return inputs


def test_all_review_families_compile_with_exact_component_geometry():
    from scripts.atp_q16_review_scope import EXTENSION, SCOPE

    observed = set()
    for path in (SCOPE, EXTENSION):
        for row in json.loads(path.read_text(encoding="utf-8"))["components"]:
            main = row["main_entrants"]
            sections = row["qualification_sections"]
            width = sections[0]
            # Deliberately neutral direct-only admission. No WC or deadline
            # is inferred for an edition from its seed review.
            shape = (main, main - len(sections), 0, len(sections), width,
                     row["main_seed_count"], len(sections), row["main_physical_capacity"], width)
            request = _seeded(shape, count=row["qualification_seed_count"])
            item, = request.editions
            fmt = item.components.format_template
            assert list(fmt.qualification_sections) == sections
            assert (fmt.main_entrants, fmt.main_seeds) == (main, row["main_seed_count"])
            assert fmt.main_entrants + fmt.main_byes == row["main_physical_capacity"]
            doc = compile_native_template_package(request)
            spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
            rule = spec.qualification_seed_rule
            assert rule.policy == row["policy"]
            assert rule.seed_count == row["qualification_seed_count"]
            assert rule.format_fingerprint == fmt.fingerprint
            observed.add(row["id"])
    assert len(observed) == 7


def _seeded_opening(shape, q_slots, *, play, count=8):
    request = _seeded(shape, bool(q_slots), count=count, q_slots=q_slots)
    item, = request.editions
    source = _source(CLOCK, shape, week=play)
    dated = item.model_copy(update={"source": source, "binding": binding(item.components, source.witness)})
    return request.model_copy(update={"editions": (_with_notice(dated),)})


@pytest.mark.parametrize("shape", [OPEN28, OPEN32], ids=["M28", "M32"])
@pytest.mark.parametrize("q_slots", [0, 2], ids=["direct", "reserves"])
@pytest.mark.parametrize("count", [4, 8])
def test_opening_seed_source_round_trip(shape, q_slots, count):
    from beta_engine.domain.tournaments.ordinary_opening_notice import checked_opening_source

    request = _seeded_opening(shape, q_slots, play=6, count=count)
    doc = compile_native_template_package(request)
    assert doc.entities[0].entity_schema_version == 11
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert spec.qualification_seed_rule.seed_count == count
    assert spec.qualification_seed_rule.wild_cards == q_slots
    assert spec.wild_card_slots == (shape[2] if q_slots else 0)
    assert spec.announcement_week.ordinal == -2
    assert checked_opening_source(spec.source_event(), spec.schedule()) == request.editions[0].opening_notice


@pytest.mark.parametrize("field", ["seed_count", "revision", "format_fingerprint", "main", "qualification", "downgrade"])
def test_opening_seed_source_rejects_relabelled_draw(field):
    from beta_engine.domain.tournaments.configured_qmain import (
        REVIEWED_MAIN_WC_OVERRIDE, REVIEWED_QUALIFICATION_WC_OVERRIDE, SEED_RULE_KEY,
    )
    from beta_engine.domain.tournaments.ordinary_opening_notice import checked_opening_source

    doc = compile_native_template_package(_seeded_opening(OPEN28, 2, play=7))
    spec, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    event = spec.source_event()
    overrides = dict(event.event_level_overrides)
    if field == "main":
        overrides[REVIEWED_MAIN_WC_OVERRIDE] = 2
        event = event.model_copy(update={"wild_cards": 2})
    elif field == "qualification":
        overrides[REVIEWED_QUALIFICATION_WC_OVERRIDE] = 3
    elif field == "downgrade":
        overrides["synthetic_opening_notice"] = spec.opening_notice.model_dump_json()
    else:
        rule = json.loads(overrides[SEED_RULE_KEY])
        rule[field] = {"seed_count": 4, "revision": 3, "format_fingerprint": "0"*64}[field]
        overrides[SEED_RULE_KEY] = json.dumps(rule)
    with pytest.raises(ValueError):
        checked_opening_source(event.model_copy(update={"event_level_overrides": overrides}), spec.schedule())


def test_opening_notice_cannot_move_to_different_seed_or_nomination_review():
    original = _seeded_opening(OPEN32, 2, play=6)
    for count, slots in ((4, 2), (8, 3)):
        other = _seeded_opening(OPEN32, slots, play=6, count=count)
        item = other.editions[0].model_copy(update={"opening_notice": original.editions[0].opening_notice})
        with pytest.raises(ValueError, match="OPENING_NOTICE_SELECTION_MISMATCH"):
            compile_native_template_package(other.model_copy(update={"editions": (item,)}))
    with pytest.raises(ValueError, match="concrete availability"):
        compile_native_template_package(original.model_copy(update={"availability_policy": None}))


@pytest.mark.parametrize("shape", [OPEN28, OPEN32], ids=["M28", "M32"])
@pytest.mark.parametrize("q_slots", [0, 2], ids=["direct", "reserves"])
def test_seeded_opening_career(tmp_path, shape, q_slots):
    # Both start weeks and both Main geometries exercise a reserve and a direct field.
    play = 6 if (shape == OPEN28) == bool(q_slots) else 7
    request = _seeded_opening(shape, q_slots, play=play)
    _exercise_seeded(tmp_path, shape, q_slots, request, 96, partial(_entry_after_notice, play=play),
                     notice_cuts=[[0, [EVENT]], [play - 5, [EVENT]], [play, [EVENT]]])
