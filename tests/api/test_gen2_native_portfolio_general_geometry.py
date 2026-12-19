"""General classic geometry through real native automatic Entry and the slot ledger."""
import json
from pathlib import Path

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import GeneralConfiguredQMainGeometry, configured_geometry_from_event
from beta_engine.domain.tournaments.fax_reference_bracket_topology import build_configured_qmain_topology
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.edition_promotion import _planned_edition
from beta_engine.experiment_gen2.native_entry_portfolio import GENERAL_KIND, reviewed_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer

DESIGN = Path(__file__).resolve().parents[1] / "support/fax_reference_season_v03.json"


def general_document(clock, shape, *, multi_week):
    raw = reviewed_package(clock).model_dump(mode="json")
    row = raw["entities"][1]
    raw["entities"] = [row]
    row.update(entity_kind=GENERAL_KIND, entity_schema_version=5)
    payload = row["payload"]

    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}

    q = [(9, n) for n in range(1, shape.qualification_rounds + 1)]
    main = ([(10 + n // 2, n % 2 + 1) for n in range(shape.main_rounds)] if multi_week
            else [(9, shape.qualification_rounds + n + 1) for n in range(shape.main_rounds)])
    payload.update(
        schema_version=GENERAL_KIND, geometry=shape.model_dump(mode="json"),
        week=at(main[-1][0]),
        qualification_slots=[s for _, s in q], main_slots=[s for _, s in main],
        round_schedule={
            "schema_version": "knockout_run_round_schedule.v1", "calendar": clock.to_metadata(),
            "qualification": [{"week": at(w), "slot": s} for w, s in q],
            "main": [{"week": at(w), "slot": s} for w, s in main],
        },
        point_table={
            **{stage: 100 - 10 * i for i, stage in enumerate(shape.main_points_stages)},
            **{stage: 7 - i for i, stage in enumerate(shape.qualification_points_stages)},
        },
    )
    payload["tuning"].update(baseline_bias=2, main_quality_target=0.0, qualification_quality_target=0.0)
    return CanonicalPackageDocument.model_validate(raw)


def test_all_reference_geometries_compile_without_fixture_specific_shapes():
    design = json.loads(DESIGN.read_text(encoding="utf-8"))
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    seen = set()
    for row in design["editions"]:
        key = (row["main_draw_size"], row["qualification_draw_size"], row["qualifier_spots"])
        if key in seen:
            continue
        seen.add(key)
        shape = GeneralConfiguredQMainGeometry(
            main_entrants=key[0], qualification_entrants=key[1], qualifier_spots=key[2])
        doc = general_document(clock, shape, multi_week=True)
        spec, = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
        event = spec.source_event()
        topology = build_configured_qmain_topology(event)
        assert configured_geometry_from_event(event) == shape
        assert topology.main.unplaced_byes == row["main_byes"]
        assert topology.main.actual_match_count_if_fully_played == row["main_match_count"]
        assert sum(q.actual_match_count_if_fully_played for q in topology.qualification_sections) == row["qualification_match_count"]
        assert spec.shape.standard_main_seeds == row["main_seeds"]
        assert topology.ranked_point_stages == (*shape.main_points_stages, *shape.qualification_points_stages)
        assert set(event.required_ranking_point_stages) == set(topology.ranked_point_stages)
        assert event.points_table_complete
        planned = _planned_edition(spec)
        assert planned.point_table == {
            stage.replace("round_of_", "round", 1): spec.point_table[stage]
            for stage in shape.main_points_stages
        }
    assert len(seen) == 18


@pytest.mark.parametrize("main,q,spots", [(1, 4, 1), (129, 4, 1), (16, 5, 2), (16, 4, 4), (4, 8, 4), (16, 258, 2), (16, 4, 0)])
def test_invalid_general_geometry_is_rejected(main, q, spots):
    with pytest.raises(ValueError, match="valid Main and equal Qualification"):
        GeneralConfiguredQMainGeometry(main_entrants=main, qualification_entrants=q, qualifier_spots=spots)


@pytest.mark.parametrize("key,multi_week", [((24, 16, 4), False), ((28, 18, 6), True)])
@pytest.mark.pr_critical
def test_actual_large_general_geometry_with_binary_or_padded_q(tmp_path, key, multi_week):
    shape = GeneralConfiguredQMainGeometry(
        main_entrants=key[0], qualification_entrants=key[1], qualifier_spots=key[2])
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = general_document(clock, shape, multi_week=multi_week)
    spec, = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
    source, db = tmp_path / "source.json", tmp_path / "large.sqlite"
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", source, "--name", "W61 general geometry",
            "--world", "official_fax_world", "--players", "96", "--seed", "802",
            "--year", "2030", "--weeks", "61", "--offset", "37", "--seasons", "2")
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    with career.serve() as tour:
        for week in range(1, 8):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        # The W8 Draw is the sole outstanding owned command.
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw"
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert receipt["entry"]["outcome"] == "drawn"
        assert len(receipt["approved_field"]["direct_main_player_ids"]) == shape.main_entrants - shape.qualifier_spots
        assert len(receipt["approved_field"]["qualification_player_ids"]) == shape.qualification_entrants
        draw = receipt["draw"]
        assert draw["main"]["bracket_size"] == shape.main_capacity
        assert len(draw["main"]["bye_slot_indexes"]) == shape.main_byes
        assert len(draw["qualification_sections"]) == shape.qualifier_spots
        for section in draw["qualification_sections"]:
            assert section["bracket_size"] == shape.qualification_section_capacity
            assert len(section["bye_slot_indexes"]) == shape.qualification_section_capacity - shape.qualification_entrants // shape.qualifier_spots
        assert draw["algorithm_version"] == ("padded_qualification_sections.v3" if multi_week else "idealized_seed_tiers.v2")
        tour.save()
        tour.step("transition", "open-play")
        opened = tour.save()
    schedule = spec.schedule()
    for week in range(9, spec.week.week + 1):
        with career.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == opened["saved_head_revision_id"]
            for pos in (*schedule.qualification, *schedule.main):
                if pos.week.week != week:
                    continue
                assert tour.view()["next_slot"]["number"] == pos.slot
                tour.step("next-slot", f"play-w{week}-s{pos.slot}")
                tour.save()
            if week == spec.week.week:
                tour.step("confirm-result", "confirm-large", edition_id=spec.edition_id)
                tour.save()
            tour.step("transition", f"open-w{week+1}")
            opened = tour.save()
    evidence = opened["edition_evidence"][spec.edition_id]
    assert len(evidence["matches"]) == shape.population - 1
    assert len(evidence["results"]) == shape.population
    assert all(row["rally_count"] for row in evidence["matches"])
    with career.serve() as tour:
        assert tour.view()["edition_evidence"][spec.edition_id] == evidence
    assert career.audit()["head"] == opened["saved_head_revision_id"]
