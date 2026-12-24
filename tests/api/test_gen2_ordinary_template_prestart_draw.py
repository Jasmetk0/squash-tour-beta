"""Cross-package proof with a native v87 lifecycle and a frozen synthetic Draw replay."""
import pytest

from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourService
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.domain.tournaments.prestart_template_package import (
    PrestartParticipationSource, compile_prestart_participation, verify_saved_prestart_participation,
)
from beta_engine.infrastructure.db.player_lifecycle_state import get_lifecycle
from tests.api.test_calendar_tour_flow import command, inspect, setup
from tests.api.test_gen2_ordinary_template_prestart_package import _adopt, _row, _selection, _state
from tests.api.test_native_canonical_knockout_turn_pro_v87 import _adoption, _v87
from tests.api.test_prestart_draw_adoption import SCOPE, _calendar, _plan
from tests.api.test_prestart_eligibility import DecisionWindow, pro_record, save_packages
from tests.api.test_prestart_entry import apply_history, dump, examples
from tests.api.test_run_edition_entry_timing_api import EVENT, PACKAGE, reviewed
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = pytest.mark.smoke
fax_source = fax.fax_source


def _notice(server, life, ranking):
    root = server.base_url + "/admin/runs/run/branches/branch/packages"
    url = root + f"/calendar/{PACKAGE}/editions/{EVENT}/entry-timing"
    version = _request("GET", url)[1]["edition_version"]
    timing, notice, publication = examples(life.week.calendar, "run", "branch", version)
    publication["rows"] = [
        {"player_id": r.player_id, "rank": r.rank, "points": r.points} for r in ranking.rows
    ]
    apply_history(root, [notice, publication])
    _, request = reviewed(server, url, timing)
    code, result = _request("POST", url + "/confirm", request)
    assert code == 200, result
    return root, notice, publication


def _import(server, life, ranking, inputs, event):
    root, notice, publication = _notice(server, life, ranking)
    clock = life.week.calendar
    at = entry_position(clock, -7)
    main = DecisionWindow(at, notice)
    wc = DecisionWindow(entry_position(clock, -5), notice, "definitive_wc", publication)
    records = tuple(pro_record(life, p, at) for p in life.players)
    # The first professional already has reviewed evidence in a separate package.
    apply_history(root, [records[0].model_dump(mode="json")], "existing-pro")
    state = _state(server)
    source = PrestartParticipationSource(
        package_id="synthetic-field", revision=1,
        selections=(_selection(state, clock, notice, publication, event.season_week),),
        professionals=records[1:],
        actions=tuple(
            _row(p, life, wc if p.player_id in inputs.wild_card_player_ids else main) for p in life.players
        ),
    )
    document = compile_prestart_participation(source, state=state, lifecycle=life)
    assert document.provenance["existing_professionals"] == {
        records[0].decision.player_id: records[0].fingerprint,
    }
    _adopt(root, document)
    save_packages(server)
    return source, document.source_fingerprint


def _context(repo):
    service = CalendarTourService(repo)
    with repo._session_factory() as session:
        ctx, state, _ = service._context(session, "run", "branch")
        life = get_lifecycle(session, **SCOPE, week=state.week)
    return service, ctx, state, life


def test_prestart_package_feeds_native_saved_draw_replay(tmp_path, fax_source, monkeypatch):
    _v87(monkeypatch, min_age=26, max_age=30)
    path = tmp_path / "history-draw.db"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, RunCalendar(61, 37, 2000, 3), count=40)
        event = _calendar(repo, fax_source)
        _, _, _, life = _context(repo)
        players = tuple(p.player_id for p in life.players)
        monkeypatch.setattr(fax, "PLAYERS", players)
        ranking = fax.ranking_snapshot(players)
        inputs = fax.in_memory_input(event, ranking)
        source, digest = _import(server, life, ranking, inputs, event)
    with ApiServer(database_url=db) as fresh:
        before = dump(path)
        service, ctx, state, life = _context(fresh.app.state.runtime.repository)
        revision = ctx[1].saved_revision
        saved = load_saved_run_package_state(revision.payload, **SCOPE)
        assert verify_saved_prestart_participation(source, state=saved, lifecycle=life) == digest
        play = entry_position(state.week.calendar, event.season_week - 1)
        plan = _plan(revision, inputs, play)
        cmd = CalendarTourCommand(**command(inspect(fresh), "adopt-saved-draw", data=_adoption(plan)))
        successor, result = service._apply(
            None, ctx, state, None, cmd, persist=False, _native_inputs=(life, None, plan),
        )
        assert result["adopted_source_plan_fingerprint"] == plan.fingerprint
        assert successor.editions[-1].draw == plan.source.draw
        assert inputs.qualification_player_ids and inputs.wild_card_player_ids
        assert dump(path) == before
