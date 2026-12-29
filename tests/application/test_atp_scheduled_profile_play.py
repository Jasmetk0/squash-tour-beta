"""Exercise the existing 19 ranked schedules independently with synthetic people and slots.

These component matches do not create an ATP Run, a real entry procedure
or any historical approval. They do use the actual draw and match services.
"""
from collections import Counter
import json

import pytest

from beta_engine.application.atp_earth_week_mapping import map_one
from beta_engine.application.atp_qualification_week_projection import project_qualification_window
from beta_engine.application.atp_saved_draw_template import compare_initial_draw_template
from beta_engine.application.atp_sporting_package_adapter import build_atp_sporting_package, parse_sporting_profile
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.atp_knockout_profile import ATPKnockoutProfile
from scripts.audit_atp_sporting_coverage import OCCURRENCE, ROOT
from tests.support.atp_scheduled_results import verify_schedule_play
from tests.support.scheduled_knockout import scheduled_plan, synthetic_phase10c_source

pytestmark = pytest.mark.smoke


def _positions(clock, data, profile):
    assert profile.qualification_date_status == "verified"
    assert (data["start_date"], data["end_date"]) == (profile.source_start_date, profile.source_end_date)
    main = map_one(season_year=data["atp_season_year"], series_id=data["series_id"], start_date=data["start_date"],
                   end_date=data["end_date"], year_source_status=data["year_source_state"])
    assert main["source_identity"] == profile.occurrence_id and not main["sporting_schedule_installed"]
    label, = main["mapped_year_weeks"]
    start = clock.calendar_to_season(label["calendar_year"], label["year_week"])
    q, = project_qualification_window(clock, profile)["run_weeks"]
    assert start.season_index == q["season_index"] and q["season_week"] < start.season_week
    return start.season_index, q["season_week"], start.season_week


def test_each_existing_v2_knockout_profile_from_qualification_to_published_points():
    clock = RunCalendar(52, 1, 2024, 3)
    calendar = json.loads((ROOT / "calendar.json").read_bytes())
    by_id = {e["source_entity_id"]: e["payload"] for e in calendar["entities"] if e["entity_kind"] == OCCURRENCE}
    seen = set()
    summary = Counter()
    fields = Counter()
    templates = Counter()
    for entity in build_atp_sporting_package().entities:
        profile = parse_sporting_profile(entity.payload)
        if not isinstance(profile, ATPKnockoutProfile):
            continue
        eid = profile.occurrence_id
        assert eid not in seen
        season, q, main = _positions(clock, by_id[eid], profile)
        # Slots, roster, bootstrap and seeds are explicit component fixtures.
        plan = scheduled_plan(entity, clock=clock, season=season, q_week=q, main_week=main, seed=555)
        shape = compare_initial_draw_template(plan)
        assert shape.edition.edition_id == eid and shape.template.qualification_sections == (4, 4, 4, 4)
        assert (shape.template.main_seeds, shape.template.qualification_seeds) == (8, 4)
        assert not shape.template.qualification_wild_cards and not shape.sporting_execution_ready
        templates[shape.template.fingerprint] += 1
        summary.update(verify_schedule_play(plan))
        fields[profile.main_entrants] += 1
        seen.add(eid)
        print("Verified independent component schedules", len(seen), dict(summary), flush=True)
    assert fields == {28: 6, 32: 13} and len(seen) == 19
    assert sorted(templates.values()) == [1, 6, 12]
    assert (summary["played"], summary["rows"], summary["byes"]) == (793, 812, 24)
    assert summary["first_losses"] + summary["unlocked"] == 24


def test_synthetic_strengths_exercise_both_first_played_outcomes_after_a_bye():
    clock = RunCalendar(52, 1, 2024, 3)
    entity = next(e for e in build_atp_sporting_package().entities if e.source_entity_id == "atp_2024_stuttgart")
    profile = parse_sporting_profile(entity.payload)
    calendar = json.loads((ROOT / "calendar.json").read_bytes())
    source = next(e["payload"] for e in calendar["entities"] if e["source_entity_id"] == entity.source_entity_id)
    season, q, main = _positions(clock, source, profile)
    plan = scheduled_plan(entity, clock=clock, season=season, q_week=q, main_week=main)
    # Keep the draw, ranking and engine unchanged. Vary only the fixture players' skills.
    bases = dict(zip(plan.draw_input.main_seed_player_ids[:4], (89, 88, 36, 35), strict=True))
    totals = verify_schedule_play(plan, bases=bases)
    assert totals["played"] == 39 and totals["byes"] == 4
    assert totals["first_losses"] > 0 and totals["unlocked"] > 0
    assert totals["first_losses"] + totals["unlocked"] == 4
    print("Verified both first played outcomes", dict(totals), flush=True)


@pytest.mark.parametrize("padded", [False, True])
def test_synthetic_full_draw_comparison_requires_exact_initial_seats_and_schema(padded):
    source, = synthetic_phase10c_source().entities
    if padded:
        payload = {**source.payload, "qualification_entrants": 6,
                   "qualification_points": {"qualifier": 7, "round_2_loss": 2, "round_1_loss": 1}}
        source = source.model_copy(update={"payload": payload})
    schema = "tournament_draw_input_authority." + ("v12" if padded else "v3")
    plan = scheduled_plan(source, clock=RunCalendar(52, 1, 2030, 2), season=0,
                          q_week=3, main_week=4, input_schema=schema)
    projection = compare_initial_draw_template(plan)
    assert projection.initial_draw_input_schema == schema
    assert projection.template.qualification_sections == ((3, 3) if padded else (2, 2))
    assert projection.qualification_physical_capacities == ((4, 4) if padded else (2, 2))
    assert projection.qualification_byes == ((1, 1) if padded else (0, 0))
    assert projection.nominal_played_match_count == (11 if padded else 9)
    inputs = plan.draw_input
    for bad in ({"qualification_seed_player_ids": inputs.qualification_seed_player_ids[::-1]},
                {"qualification_player_ids": inputs.qualification_player_ids[:-1]},
                {"event_id": "foreign"}, {"draw_seed": inputs.draw_seed + 1}):
        edited = plan.model_copy(update={"draw_input": inputs.model_copy(update=bad)})
        with pytest.raises(ValueError):
            compare_initial_draw_template(edited)
