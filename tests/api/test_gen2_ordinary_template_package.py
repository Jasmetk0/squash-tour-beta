"""Real synthetic L5 acceptance, from a pinned template through both lineages."""
from contextlib import closing
import json
import subprocess
import sys

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.players.turn_pro_perception import default_self_perception_policy
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRoundPosition, KnockoutRunSchedule,
)
from beta_engine.domain.tournaments.ordinary_edition_template import ScheduledEditionInput
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeEditionProfile, NativeTemplateInput, NativeTemplatePackage,
    compile_native_template_package, inspect_native_ordinary_editions,
    verify_native_template_package, verify_saved_template_selection,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.domain.test_ordinary_edition_template import (
    SHAPES, award_template, binding, components, format_template, timing_template,
)
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer

pytestmark = pytest.mark.pr_critical
EVENT = "synthetic-template-open"
CLOCK = RunCalendar.earth_default(start_year=2030, season_count=2)
# Main, direct, WC, sections, entrants per Q, seeds M/Q, physical capacities M/Q.
SMALL = (6, 4, 0, 2, 4, 2, 2, 8, 4)
PADDED = (6, 4, 0, 2, 3, 2, 2, 8, 4)


def _source(clock, shape, *, event=EVENT, season=0, week=9):
    def rounds(at, capacity):
        position = RunWeekPosition(calendar=clock, season_index=season, week=at)
        return tuple(KnockoutRoundPosition(week=position, slot=n)
                     for n in range(1, capacity.bit_length()))

    return ScheduledEditionInput(
        edition_id=event,
        schedule=KnockoutRunSchedule(
            calendar=clock,
            qualification=rounds(week, shape[-1]),
            main=rounds(week + 1, shape[-2]),
        ),
    )


def _selection(source, shape=SMALL, **changes):
    timing = timing_template(
        announcement_before_play_weeks=7, first_operation_before_play_weeks=5,
        main_open_before_play_weeks=5, final_commitment_before_play_weeks=3,
    )
    parts = components(shape, **{"timing_template": timing, **changes})
    profile = NativeEditionProfile(
        name="Synthetic template Open", seed=891, host_country="BOG", region="EUROPE",
        site_id="synthetic-site", decision_slots_per_week=2,
        tuning=EntryTuningConfig(baseline_bias=20, main_quality_target=0.0, qualification_quality_target=0.0),
        perception=default_self_perception_policy(),
    )
    return NativeTemplateInput(
        binding=binding(parts, source.witness), components=parts, source=source, profile=profile,
    )


def _request(*editions, clock=CLOCK):
    return NativeTemplatePackage(
        package_id="synthetic-ordinary", revision=1, calendar=clock, editions=editions,
    )


@pytest.mark.parametrize("shape", [SMALL, PADDED, (128, 104, 0, 24, 8, 32, 48, 128, 8)])
def test_exact_native_compilation_roundtrip(shape):
    item = _selection(_source(CLOCK, shape), shape)
    request = _request(item)
    doc = compile_native_template_package(request)
    copy = CanonicalPackageDocument.model_validate_json(doc.model_dump_json())
    assert verify_native_template_package(request, copy).source_fingerprint == doc.source_fingerprint
    spec, = _read_edition_document(copy.entities, CLOCK, copy.explicit_scope).editions
    assert spec.schedule().fingerprint == item.binding.schedule.schedule_fingerprint
    assert spec.first_play.week == 9
    assert spec.week.week == 10
    assert spec.dates()["ranking_publication_week"].week == 5
    assert spec.point_table["champion"] == 100
    assert spec.shape.qualification_section_capacity == shape[-1]


@pytest.mark.parametrize("tamper", ["points", "provenance", "revision"])
def test_verify_recompiles_from_external_selection(tamper):
    request = _request(_selection(_source(CLOCK, SMALL)))
    doc = compile_native_template_package(request)
    raw = doc.model_dump(mode="json")
    if tamper == "points":
        raw["entities"][0]["payload"]["point_table"]["champion"] += 1
    elif tamper == "provenance":
        raw["provenance"].clear()
    else:
        raw["source_version"] += 1
    with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
        verify_native_template_package(request, CanonicalPackageDocument.model_validate(raw))


def test_equal_resolved_values_still_pin_component_revision():
    source = _source(CLOCK, SMALL)
    a = compile_native_template_package(_request(_selection(source)))
    updated = _selection(source, format_template=format_template(SMALL, revision=2))
    b = compile_native_template_package(_request(updated))
    assert a.entities == b.entities
    assert a.source_fingerprint != b.source_fingerprint


@pytest.mark.parametrize(("shape", "error"), [
    (SHAPES[0], "MAIN_WC_REVIEW_REQUIRED"),
    (SHAPES[3], "NATIVE_Q_REQUIRED"),
])
def test_no_silent_fallback_to_ordinary_direct_admission(shape, error):
    with pytest.raises(ValueError, match=error):
        compile_native_template_package(_request(_selection(_source(CLOCK, shape), shape)))


@pytest.mark.parametrize("week", [1, 5, 6, 7])
def test_no_prestart_substitution(week):
    row = _selection(_source(CLOCK, SMALL, week=week))
    with pytest.raises(ValueError, match="PRESTART_BINDING_REQUIRED"):
        compile_native_template_package(_request(row))


def test_unimplemented_seed_policy_blocks_native_document():
    fmt = format_template(SMALL, qualification_seed_policy="template-count.v1")
    row = _selection(_source(CLOCK, SMALL), format_template=fmt)
    with pytest.raises(ValueError, match="Q_SEED_POLICY_RUNTIME_REQUIRED"):
        compile_native_template_package(_request(row))


def test_native_preflight_keeps_later_edition_blockers_and_does_not_compile_a_partial_package():
    good = _selection(_source(CLOCK, SMALL, event="synthetic-preflight-a"))
    too_early = _selection(_source(CLOCK, SMALL, event="synthetic-preflight-b", week=7))
    explicit_q = format_template(SMALL, revision=2, qualification_seed_policy="template-count.v1")
    seed = _selection(_source(CLOCK, SMALL, event="synthetic-preflight-c", week=17), format_template=explicit_q)
    separate = good.components.timing_template.model_copy(update={
        "revision": 2, "ranking_reference_rule": "separate-reference-proposal.v1",
        "main_ranking_publication_before_play_weeks": 4,
        "qualification_ranking_publication_before_play_weeks": 3,
    })
    both = _selection(
        _source(CLOCK, SMALL, event="synthetic-preflight-d", week=21),
        format_template=explicit_q, timing_template=separate,
    )
    unranked_awards = award_template(SMALL, ranked=False).model_copy(update={"revision": 2})
    unranked = _selection(
        _source(CLOCK, SMALL, event="synthetic-preflight-e", week=23), award_template=unranked_awards,
    )
    q_wild_cards = format_template(SMALL, revision=3, qualification_wild_cards=1)
    no_review = _selection(
        _source(CLOCK, SMALL, event="synthetic-preflight-f", week=25), format_template=q_wild_cards,
    )
    request = _request(good, too_early, seed, both, unranked, no_review)
    result = inspect_native_ordinary_editions(request)
    assert [row.edition_id for row in result] == [item.source.edition_id for item in request.editions]
    assert [row.blockers for row in result] == [
        (), ("timing:PRESTART_BINDING_REQUIRED",), ("format:Q_SEED_POLICY_RUNTIME_REQUIRED",),
        ("format:Q_SEED_POLICY_RUNTIME_REQUIRED", "timing:SEPARATE_RANKING_REFERENCES_REQUIRE_POLICY"),
        ("NATIVE_RANKED_REQUIRED",), ("NATIVE_Q_WC_REVIEW_REQUIRED",),
    ]
    doc = compile_native_template_package(_request(good))
    native, = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
    assert (result[0].resolved_kind, result[0].resolved_fingerprint) == (native.schema_version, native.fingerprint)
    assert len({row.selection_fingerprint for row in result}) == len(request.editions)
    assert all(row.resolved_kind is None and row.resolved_fingerprint is None for row in result[1:])
    assert result == inspect_native_ordinary_editions(request)
    concrete = request.model_copy(update={"availability_policy": "concrete-same-venue-slots.v1"})
    revised = inspect_native_ordinary_editions(concrete)
    assert [row.blockers for row in revised] == [row.blockers for row in result]
    assert revised[0].selection_fingerprint != result[0].selection_fingerprint
    assert revised[0].resolved_fingerprint != result[0].resolved_fingerprint
    with pytest.raises(ValueError, match="PRESTART_BINDING_REQUIRED"):
        compile_native_template_package(request)


def test_native_preflight_refuses_invalid_scope_and_unbound_schedule():
    good = _selection(_source(CLOCK, SMALL))
    with pytest.raises(ValueError, match="NATIVE_COMPATIBILITY_DUPLICATE_EDITION"):
        inspect_native_ordinary_editions(_request(good, good))
    foreign_plan = _source(CLOCK, SMALL, week=13)
    changed = good.model_copy(update={"source": foreign_plan})
    with pytest.raises(ValueError, match="EDITION_SCHEDULE_WITNESS_MISMATCH"):
        inspect_native_ordinary_editions(_request(changed))


def _second(shape=SMALL, *, season=0, week=17, **changes):
    source = _source(CLOCK, shape, event="synthetic-template-second", season=season, week=week)
    return _selection(source, shape, **changes)


@pytest.mark.parametrize("kind", ["format", "award", "timing"])
def test_one_revision_cannot_mean_two_things_in_the_same_career(kind):
    first = _selection(_source(CLOCK, SMALL))
    parts = first.components
    if kind == "format":
        second = _second(PADDED)
    elif kind == "award":
        table = parts.award_template
        champion, *rest = table.main_awards
        change = champion.model_copy(update={"points": 101})
        second = _second(award_template=table.model_copy(update={"main_awards": (change, *rest)}))
    else:
        timing = parts.timing_template.model_copy(update={"announcement_before_play_weeks": 8})
        second = _second(timing_template=timing)
    # Both are individually coherent, including the edition-specific references.
    for single in (first, second):
        assert len(compile_native_template_package(_request(single)).entities) == 1
    with pytest.raises(ValueError, match="NATIVE_COMPONENT_REVISION_CONFLICT"):
        compile_native_template_package(_request(first, second))


def test_exact_reuse_and_explicit_revisions_survive_a_season_boundary():
    first = _selection(_source(CLOCK, SMALL))
    for second in (_second(season=1, week=3),
                   _second(PADDED, season=1, week=3, format_template=format_template(PADDED, revision=2))):
        request = _request(first, second)
        doc = compile_native_template_package(request)
        early, late = _read_edition_document(doc.entities, CLOCK, doc.explicit_scope).editions
        assert early.schedule() == first.source.schedule
        assert late.schedule() == second.source.schedule
        dates = late.dates()
        assert (late.announcement_week.season_index, late.announcement_week.week) == (0, 48)
        assert [dates[k].ordinal for k in ("main_open", "main_close", "qualification_close")] == [49, 50, 51]
        assert dates["ranking_publication_week"] == dates["main_close"]
        assert (late.draw_week.season_index, late.draw_week.week) == (1, 2)
        assert (late.first_play.season_index, late.first_play.week) == (1, 3)
        with pytest.raises(ValueError, match="NATIVE_TEMPLATE_PACKAGE_MISMATCH"):
            verify_native_template_package(_request(first), doc)


@pytest.mark.parametrize("duplicate", [True, False])
def test_native_portfolio_keeps_unique_ordered_edition_ownership(duplicate):
    first = _selection(_source(CLOCK, SMALL))
    with pytest.raises(ValueError, match="distinct owned Editions"):
        compile_native_template_package(_request(first if duplicate else _second(), first))


@pytest.mark.parametrize("tamper", ["provenance", "points", "missing", "new-version"])
def test_saved_package_is_checked_against_an_independent_selection(tamper):
    request = _request(_selection(_source(CLOCK, SMALL)))
    doc = compile_native_template_package(request)
    saved = snapshot_new_run_packages((doc,), "synthetic-run", "original")
    verify_saved_template_selection(request, saved)
    if tamper == "provenance":
        saved.package_versions[0].provenance.clear()
    elif tamper == "points":
        saved.entities[0].payload["point_table"]["champion"] += 1
    elif tamper == "missing":
        saved = saved.model_copy(update={"entities": ()})
    else:
        request = request.model_copy(update={"revision": 2})
    with pytest.raises(ValueError, match="SAVED_TEMPLATE_"):
        verify_saved_template_selection(request, saved)


def _inspect(career, pointer, request, view, *bindings, group_formats=(), edition_ids=None, seed_review=None,
             notice_cuts=None, expected_entry_policies=None):
    if edition_ids is None:
        edition_ids = tuple(item.source.edition_id for item in request.editions)
    assert set(edition_ids) <= {item.source.edition_id for item in request.editions}
    matches = [m for eid in edition_ids for m in view["edition_evidence"][eid]["matches"]]
    assert len({m["match_id"] for m in matches}) == len(matches)
    assert len(bindings) == len(edition_ids)
    assert {raw["draw_input"]["event_id"] for raw in bindings} == set(edition_ids)
    expected = {m["match_id"]: (m["rally_count"], m["winner_player_id"], 5) for m in matches}
    for mid, best_of in group_formats:
        assert mid not in expected
        expected[mid] = (None, None, best_of)
    data = {
        "selection": request.model_dump_json(),
        "bindings": bindings,
        "revision": view["saved_head_revision_id"],
        "matches": expected,
    }
    if expected_entry_policies is not None:
        data["expected_entry_policies"] = expected_entry_policies
    if notice_cuts is not None:
        data["notice_cuts"] = notice_cuts
    if seed_review is not None:
        data["seed_review"] = seed_review
    _audit_saved_evidence(career, pointer, data)


def _audit_saved_evidence(career, pointer, data):
    subprocess.run(
        [sys.executable, "-m", "tests.support.ordinary_template_audit",
         str(career.database), career.run, career.source, pointer],
        input=json.dumps(data), text=True, check=True, timeout=120,
    )


def _create(tmp_path, request, *, players=48, entry_result=None):
    doc = compile_native_template_package(request)
    source = tmp_path / "synthetic.json"
    db = (tmp_path / "career.sqlite").absolute()
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    checked = verify_native_template_package(
        request, CanonicalPackageDocument.model_validate_json(source.read_bytes()),
    )
    clock = request.calendar
    args = ("create", db, "--edition-package", source, "--name", "Synthetic native W52",
            "--world", "official_fax_world", "--players", str(players), "--seed", "802",
            "--year", str(clock.start_year), "--weeks", str(clock.weeks_per_year),
            "--offset", str(clock.season_start_year_week), "--seasons", str(clock.season_count))
    if entry_result is not None:
        args += ("--experimental-entry-result", entry_result)
    preview = run_cli(*args)
    assert preview["edition_package"]["source_fingerprint"] == checked.source_fingerprint
    assert not db.exists()
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    assert career.opening["edition_package"] == preview["edition_package"]
    source.unlink()  # only this disposable input, never a package from the repository
    return career


def _entry(tour):
    assert tour.view()["entry_portfolio"]["edition_lists"] == []
    receipts = {}
    for week in range(1, 8):
        receipts[week] = finish_due(tour, week)
        tour.step("transition", f"open-w{week+1}")
        saved = tour.save()
        if week == 1:
            public = saved["state"]["transitions"][-1]["public_event"]
            assert public["announced_edition_ids"] == [EVENT]
    assert [len(receipts[w]) for w in (4, 5, 6)] == [2, 2, 2]
    assert len({r["rankings"][EVENT] for w in (5, 6) for r in receipts[w]}) == 1


def _draw(tour):
    due = tour.view()["pending_auto_entry"]
    assert due["stage"] == "draw"
    receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
    assert receipt["entry"]["outcome"] == "drawn"
    draw = receipt["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == 2
    assert len(draw["qualification_sections"]) == 2
    field = receipt["approved_field"]
    assert len(field["direct_main_player_ids"]) == 4
    assert len(field["qualification_player_ids"]) == 8
    for bracket in [draw["main"], *draw["qualification_sections"]]:
        seeded = [slot for slot in bracket["slots"] if slot.get("seed_number") is not None]
        assert len(seeded) == (2 if bracket is draw["main"] else 1)
    return tour.save()


def _play(tour, rounds):
    played = []
    for pos in rounds:
        assert tour.view()["next_slot"]["number"] == pos.slot
        receipt = tour.step("next-slot", f"w{pos.week.ordinal + 1}-slot-{pos.slot}")
        played.append(receipt["match_ids"])
        tour.save()
    return played


def test_repeated_season_week_has_distinct_saved_slot_commands():
    from unittest.mock import Mock, call

    tour = Mock()
    tour.view.return_value = {"next_slot": {"number": 1}}
    tour.step.return_value = {"match_ids": []}
    for season in (0, 1):
        schedule = _source(CLOCK, SMALL, season=season, week=50).schedule
        _play(tour, [schedule.qualification[0], schedule.main[0]])
    assert tour.step.call_args_list == [
        call("next-slot", f"w{week}-slot-1") for week in (50, 51, 102, 103)
    ]
    assert tour.save.call_count == 4


def _main_points_from_played_matches(matches, rounds, results):
    # Master §15.4. In this completed fixture, only a real Main win unlocks
    # a higher award. Neither Q wins nor a Main BYE count as a Main win.
    assert [len(r) for r in rounds] == [2, 2, 1]
    winners = {m["match_id"]: m["winner_player_id"] for m in matches}
    quarter, semi, final = ({winners[mid] for mid in group} for group in rounds)
    assert len(quarter) == len(semi) == 2 and len(final) == 1
    assert final < semi
    main = {r["player_id"]: r["main_points"] for r in results if r["main_points"]}
    assert len(main) == 6
    assert quarter | semi <= main.keys()
    expected = dict.fromkeys(main, 70)
    for players, points in ((quarter, 80), (semi, 90), (final, 100)):
        expected.update(dict.fromkeys(players, points))
    assert main == expected
    return len(semi - quarter)  # BYE holders who won their first real match


def _published_results(view, rounds):
    evidence = view["edition_evidence"][EVENT]
    matches, results = evidence["matches"], evidence["results"]
    assert len(matches) == len({row["match_id"] for row in matches}) == 11
    assert all(m["rally_count"] > 0 for m in matches)
    assert len(results) == 12
    bye_wins = _main_points_from_played_matches(matches, rounds, results)
    print(f"W52 Main BYE first-match losses={2-bye_wins}")
    assert sorted(row["qualification_points"] for row in results) == [0]*4 + [3]*6 + [20]*2
    ranking = view["state"]["rankings"][-1]["rows"]
    awarded = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in results}
    assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == awarded
    return sum(row["rally_count"] for row in matches)


def _check_lineages(career, draw, published, request, *, notice_cuts=None, expected_entry_policies=None):
    original = published["saved_head_revision_id"]
    target = draw["saved_head_revision_id"]
    branch = "template-fork"
    career.fork(branch=branch, revision="template-fork-root")
    with career.serve(branch=branch) as tour:
        assert tour.view()["edition_evidence"] == published["edition_evidence"]
        tour.restore(target)
    with career.serve(branch=branch) as tour:
        assert tour.view()["tour_fingerprint"] == draw["tour_fingerprint"]
        tour.restore(original)
        restored = tour.view()
        assert restored["edition_evidence"] == published["edition_evidence"]
        assert restored["tour_fingerprint"] == published["tour_fingerprint"]
    assert career.audit(branch=branch)["head"] == restored["saved_head_revision_id"]
    assert career.audit()["head"] == original
    row, = draw["state"]["editions"]
    _inspect(career, career.source, request, published, row["canonical_binding"], notice_cuts=notice_cuts,
             expected_entry_policies=expected_entry_policies)
    _inspect(career, branch, request, restored, row["canonical_binding"], notice_cuts=notice_cuts,
             expected_entry_policies=expected_entry_policies)
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def test_template_w52_real_entry_draw_play_publish_and_recovery(tmp_path):
    source = _source(CLOCK, SMALL)
    _play_template_career(tmp_path, _request(_selection(source)))


def _play_template_career(tmp_path, request, *, entry=_entry, notice_cuts=None, check_draw=None,
                          expected_entry_policies=None):
    source = request.editions[0].source
    career = _create(tmp_path, request)
    with career.serve() as tour:
        entry(tour)
        draw = _draw(tour)
        if check_draw is not None:
            check_draw(draw["state"]["editions"][0]["canonical_binding"]["draw_input"])
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, source.schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main_rounds = _play(tour, source.schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    rallies = _published_results(published, main_rounds)
    _check_lineages(career, draw, published, request, notice_cuts=notice_cuts,
                    expected_entry_policies=expected_entry_policies)
    print(f"W52 matches=11 players=12 rallies={rallies} replay=2 restore=2 fork=1 saved_log_checks=22")


@pytest.mark.parametrize(("season", "week", "expected"), [
    (0, 7, {"announcement"}),
    (0, 5, {"announcement", "first_operation", "main_open", "default_ranking_completed_week"}),
    (0, 4, {
        "announcement", "first_operation", "main_open", "main_close", "default_ranking_completed_week",
        "main_ranking_publication", "qualification_ranking_publication",
    }),
    (0, 1, {
        "announcement", "first_operation", "main_open", "main_close", "qualification_open",
        "qualification_close", "final_commitment", "draw", "default_ranking_completed_week",
        "main_ranking_publication", "qualification_ranking_publication",
    }),
    (0, 9, set()),
    (1, 4, set()),
])
def test_preflight_names_prestart_positions_without_substituting_a_publication(season, week, expected):
    request = _request(_selection(_source(CLOCK, SMALL, season=season, week=week)))
    report, = inspect_native_ordinary_editions(request)
    assert report.prestart_positions == tuple(sorted(expected))
    if expected:
        assert report.blockers == ("timing:PRESTART_BINDING_REQUIRED",)
        with pytest.raises(ValueError, match="PRESTART_BINDING_REQUIRED"):
            compile_native_template_package(request)
    else:
        assert not report.blockers
        assert report.resolved_kind is not None


def test_main_release_scope_cannot_also_allocate_by_review_opening_or_phase():
    from types import SimpleNamespace
    from beta_engine.experiment_gen2.ordinary_template_package import _require_release_scope

    item = _selection(_source(CLOCK, SMALL))
    shape = object()
    classic = SimpleNamespace(qualification_seed_policy="master-classic.v1")
    release = SimpleNamespace(shape=shape, template=classic)
    _require_release_scope(shape, item, release)
    for field in ("opening_notice", "phase_policy", "nominations"):
        with pytest.raises(ValueError, match="NATIVE_MAIN_RELEASE_SCOPE"):
            _require_release_scope(shape, item.model_copy(update={field: object()}), release)
    with pytest.raises(ValueError, match="NATIVE_MAIN_RELEASE_SCOPE"):
        _require_release_scope(object(), item, release)
    seeded = SimpleNamespace(qualification_seed_policy="template-count.v2")
    with pytest.raises(ValueError, match="NATIVE_MAIN_RELEASE_SCOPE"):
        _require_release_scope(shape, item, SimpleNamespace(shape=shape, template=seeded))
