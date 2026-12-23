"""Real synthetic L5 acceptance, from a pinned template through both lineages."""
from contextlib import closing

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.entries import EntryTuningConfig
from beta_engine.domain.players.turn_pro_perception import default_self_perception_policy
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.knockout_run_schedule import (
    KnockoutRoundPosition, KnockoutRunSchedule,
)
from beta_engine.domain.tournaments.ordinary_edition_template import ScheduledEditionInput
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.ordinary_template_package import (
    NativeEditionProfile, NativeTemplateInput, NativeTemplatePackage,
    compile_native_template_package, verify_native_template_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.domain.test_ordinary_edition_template import (
    SHAPES, binding, components, format_template, timing_template,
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


def _create(tmp_path, request):
    doc = compile_native_template_package(request)
    source = tmp_path / "synthetic.json"
    db = (tmp_path / "career.sqlite").absolute()
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    checked = verify_native_template_package(
        request, CanonicalPackageDocument.model_validate_json(source.read_bytes()),
    )
    args = ("create", db, "--edition-package", source, "--name", "Synthetic native W52",
            "--world", "official_fax_world", "--players", "48", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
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
    for pos in rounds:
        assert tour.view()["next_slot"]["number"] == pos.slot
        tour.step("next-slot", f"w{pos.week.week}-slot-{pos.slot}")
        tour.save()


def _published_results(view):
    evidence = view["edition_evidence"][EVENT]
    matches, results = evidence["matches"], evidence["results"]
    assert len(matches) == len({row["match_id"] for row in matches}) == 11
    assert all(m["rally_count"] > 0 for m in matches)
    assert len(results) == 12
    assert sorted(row["main_points"] for row in results) == [0]*6 + [70, 70, 80, 80, 90, 100]
    assert sorted(row["qualification_points"] for row in results) == [0]*4 + [3]*6 + [20]*2
    ranking = view["state"]["rankings"][-1]["rows"]
    awarded = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in results}
    assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == awarded
    return sum(row["rally_count"] for row in matches)


def _check_lineages(career, draw, published):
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
    with closing(career.sqlite()) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


def test_template_w52_real_entry_draw_play_publish_and_recovery(tmp_path):
    source = _source(CLOCK, SMALL)
    career = _create(tmp_path, _request(_selection(source)))
    with career.serve() as tour:
        _entry(tour)
        draw = _draw(tour)
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, source.schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        _play(tour, source.schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    rallies = _published_results(published)
    _check_lineages(career, draw, published)
    print(f"W52 matches=11 players=12 rallies={rallies} replay=2 restore=2 fork=1")
