"""Run the shared source loader over captured SQLite Finals components from #2084."""

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.saved_fax_finals_draw_source import validate_saved_fax_finals_draw_source
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding,
    NativeCanonicalRoundSchedule,
    saved_ranked_point_table,
)
from beta_engine.infrastructure.db.run_package_state import (
    capture_saved_run_package_state,
    put_run_package_state,
)
from beta_engine.infrastructure.db.simulation_slot_state import load_saved_simulation_slot_component
from tests.application import test_pre_alpha_fax_finals_race as race_cases
from tests.application.test_pre_alpha_fax_finals_race import (
    _capture,
    _source,
    finals_db,
    finals_draw,
)
from tests.infrastructure.test_fax_reference_player_draw import copied_state
from tests.support.fax_reference import fax_finals_plan


@pytest.fixture(autouse=True)
def bind_synthetic_race_fixture_to_captured_calendar(monkeypatch):
    make_inputs = race_cases._race_inputs

    def inputs_with_captured_calendar(tmp_path):
        plan, inputs, sources = make_inputs(tmp_path)
        document = _source(tmp_path).build_document(plan.season, finals_plan=plan)
        calendar = CalendarPackageRunAdapter.project_calendar(
            copied_state(document), package_id=document.package_id,
        )
        return plan, inputs | {
            "calendar": calendar,
            "configuration": inputs["configuration"].model_copy(update={
                "calendar_content_fingerprint": calendar.content_fingerprint,
            }),
        }, sources

    monkeypatch.setattr(race_cases, "_race_inputs", inputs_with_captured_calendar)


def test_captured_finals_source_matches_race_and_effective_draw(tmp_path, finals_db, finals_draw):
    version, projection, draw_input, draw, _ = finals_draw
    fixture = FaxReferenceFinalsPlan.model_validate(fax_finals_plan())
    document = _source(tmp_path).build_document(fixture.season, finals_plan=fixture)
    state = copied_state(document)
    scope = {"run_id": "run", "branch_id": "branch"}
    payload = _capture(finals_db)
    with finals_db.begin() as session:
        put_run_package_state(session, state)
        capture_saved_run_package_state(session, payload, **scope)

    source = read_saved_fax_draw(
        payload, **scope, season=fixture.season, event_id=fixture.finals_event_id,
    )
    assert source.schema_version == "fax_reference_player_draw.v2"
    assert source.draw_input == draw_input
    assert source.draw_input.schema_version == f"tournament_draw_input_authority.{version}"
    assert source.draw == draw
    assert saved_ranked_point_table(source.source_event) == fixture.ranking_points_table
    frozen = freeze_knockout_feeder_plan(
        source=source, source_saved_revision_id="diagnostic-saved",
        source_saved_content_hash="a" * 64, calendar=RunCalendar.fax_default(),
    )
    binding = NativeCanonicalDrawBinding.from_plan(frozen, NativeCanonicalRoundSchedule(
        schema_version="native_canonical_round_schedule.v2", qualification=(), main=(1, 2, 3),
    ))
    assert binding.plan(draw) == frozen
    assert len(frozen.topology.plans) == 7

    component = load_saved_simulation_slot_component(payload, **scope)
    row, = [r for r in component["draw_inputs"] if r["event_id"] == fixture.finals_event_id]
    with pytest.raises(ValueError, match="differ from the reviewed Calendar"):
        validate_saved_fax_finals_draw_source(
            component, row, draw_input, event=source.source_event,
            calendar_content_fingerprint="0" * 64,
        )
    with pytest.raises(ValueError, match="requires exactly one participant snapshot"):
        validate_saved_fax_finals_draw_source(
            component | {"finals_participant_snapshots": []}, row, draw_input,
            event=source.source_event, calendar_content_fingerprint=projection.content_fingerprint,
        )
    if version == "v11":
        with pytest.raises(ValueError, match="lacks accepted replacement evidence"):
            validate_saved_fax_finals_draw_source(
                component | {"finals_replacement_authorities": []}, row, draw_input,
                event=source.source_event, calendar_content_fingerprint=projection.content_fingerprint,
            )
