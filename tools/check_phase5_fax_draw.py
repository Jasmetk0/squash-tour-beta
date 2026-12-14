"""Cross-branch synthetic fixtures only. Never used by a real FAX run."""

from types import SimpleNamespace

import pytest

from beta_engine.application.native_canonical_draw_adoption import adopt_saved_draw
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_tour import CalendarTourTransition
from beta_engine.domain.tournaments.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.experiment_gen2.fax_finals_draw import capture, parse
from beta_engine.experiment_gen2.fax_finals_entry import COMMAND, SCOPE, receipt
from beta_engine.experiment_gen2.fax_finals_notice import PLAN, notice
from beta_engine.experiment_gen2.saved_draw import reviewed_schedule
from tests.support.check_phase4_fax_draw import envelope, fixture, packages


def test_repeated_capture_selects_same_draw_and_requires_public_transition(tmp_path, packages):
    plan, inputs, sources = fixture._race_inputs(tmp_path)
    assert canonical_hash(plan.model_dump(mode="json")) == PLAN
    race = fixture.build_canonical_world_tour_finals_race_snapshot(**inputs, tournament_sources=sources)
    selection, selected = fixture._selection(plan, inputs, race, sources)
    authorities = (inputs["configuration"], race, selection, selected)
    component = capture(authorities, 200001, plan)
    assert component == capture(authorities, 200001, plan)
    root = SimpleNamespace(
        schema_version="fax_sporting_root.v1", package_fingerprint=packages.fingerprint,
        model_dump=lambda **kw: {"schema_version": "fax_sporting_root.v1", "package_fingerprint": packages.fingerprint},
    )
    at = plan.planned_announcement()
    week = entry_position(at.calendar, at.ordinal + 1)
    cp = SimpleNamespace(week=week, competition_root=root, tournaments=(),
                         players=tuple(SimpleNamespace(player_id=p.player_id) for p in selected.participants))
    owner = dict(run_id="run", branch_id="branch")
    rt = SimpleNamespace(**owner, payload=envelope({"content": {}}, packages), saved=cp)
    source = parse(rt, component, plan)
    assert source.draw_input.finals_participant_selection_fingerprint == selected.fingerprint
    proof = freeze_knockout_feeder_plan(source=source, source_saved_revision_id="diagnostic",
                                       source_saved_content_hash=canonical_hash(component), calendar=at.calendar)
    schedule = reviewed_schedule(source)
    assert schedule.qualification == () and schedule.main == (2, 4, 6)
    public = dict(kind="week_transition_completed", announced_edition_ids=[FINALS_ID], source_command_id="publish",
                  fax_finals_announcement=notice(plan, source.source_event),
                  week=at.model_dump(mode="json"), ranking_fingerprint="e" * 64)
    t = CalendarTourTransition(
        command_id="publish", completed_week=entry_position(at.calendar, at.ordinal - 1), target_week=at,
        sporting_advance_fingerprint="a"*64, ranking_fingerprint="e"*64, health_fingerprint="c"*64,
        ages=(), retired_player_ids=(), public_event=public,
    )
    entry = dict(schema_version="fax_finals_week.v1", week=week.model_dump(mode="json"), draws=[FINALS_ID],
                 publication=canonical_hash(t.model_dump(mode="json")), selection=selected.fingerprint,
                 race=race.fingerprint, component=component)
    row = SimpleNamespace(command_id=COMMAND, request={"command": {
        "action": "resolve-live-entry", "data": SCOPE, "command_id": COMMAND,
    }}, result=dict(command_id=COMMAND, action="resolve-live-entry", entry=entry))
    state = SimpleNamespace(**owner, schema_version="calendar_tour_authority.v5", week=week,
                            opening_finals_race=object(), slot_cursor=0, editions=(), transitions=(t,), receipts=(row,))
    assert receipt(state) == row
    cmd = SimpleNamespace(command_id="adopt", edition_id=None, expected_saved_head="diagnostic", data={
        "season": plan.season, "event_id": FINALS_ID, "source_plan_fingerprint": proof.fingerprint,
        "schedule": schedule.model_dump(mode="json"),
    })

    def adopt():
        return adopt_saved_draw(None, (at.calendar, None, None, None, cp, cp, None), state, cmd, replay_plan=proof)

    assert adopt().edition.announcement_week == at
    for field in ("publication", "race", "selection"):
        old = entry[field]
        entry[field] = "0"*64
        with pytest.raises(ValueError, match="future announcement"):
            adopt()
        entry[field] = old
    t.public_event["announced_edition_ids"] = []
    entry["publication"] = canonical_hash(t.model_dump(mode="json"))
    with pytest.raises(ValueError, match="future announcement"):
        adopt()
    state.transitions = ()
    with pytest.raises(ValueError, match="future announcement"):
        adopt()
