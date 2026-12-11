"""Replay a synthetic prestart Draw through the native adoption command and Saved history."""

import pytest

from beta_engine.application.calendar_package_run_adapter import (
    CalendarPackageRunAdapter,
)
from beta_engine.application.calendar_tour_service import (
    CalendarTourCommand,
    CalendarTourService,
)
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.canonical_knockout_feeders import (
    freeze_knockout_feeder_plan,
)
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding
from beta_engine.infrastructure.db.player_lifecycle_state import get_lifecycle
from beta_engine.infrastructure.db.run_package_state import (
    load_saved_run_package_state,
    put_run_package_state,
)
from tests.api.test_calendar_tour_flow import command, inspect, setup
from tests.api.test_native_canonical_knockout_turn_pro_v87 import _adoption, _v87
from tests.api.test_prestart_eligibility import action, pro_record, save_packages
from tests.api.test_prestart_entry import apply_history, dump, examples
from tests.api.test_run_edition_entry_timing_api import EVENT, PACKAGE, reviewed
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.infrastructure import test_fax_reference_player_draw as fax

pytestmark = pytest.mark.smoke
fax_source = fax.fax_source
SCOPE = {"run_id": "run", "branch_id": "branch"}


def _calendar(repo, source):
    # Borrow only Gold geometry for an explicitly disposable, unranked Edition.
    calendar, doc = source
    gold = next(
        e for e in calendar.events if e.season_week == 4 and e.main_draw_size == 24
    )
    entity = next(e for e in doc.entities if e.source_entity_id == gold.event_id)
    raw = gold.model_dump(mode="json") | {
        "event_id": EVENT,
        "event_name": "Synthetic historical adoption",
        "ranking_status": "unranked",
        "ranking_points_table": {},
        "point_distribution": None,
    }
    event = entity.model_copy(update={"source_entity_id": EVENT, "payload": raw})
    doc = doc.model_copy(update={"entities": (doc.entities[0], event)})
    packages = fax.copied_state(doc)
    with repo._session_factory.begin() as session:
        put_run_package_state(session, packages)
    return CalendarPackageRunAdapter.project_calendar(
        packages, package_id=PACKAGE
    ).calendar.events[0]


def _history(server, life, inputs, ranking, case):
    root = server.base_url + "/admin/runs/run/branches/branch/packages"
    url = root + f"/calendar/{PACKAGE}/editions/{EVENT}/entry-timing"
    clock = life.week.calendar
    version = _request("GET", url)[1]["edition_version"]
    timing, notice, publication = examples(clock, "run", "branch", version)
    publication["rows"] = [
        {"player_id": r.player_id, "rank": r.rank, "points": r.points}
        for r in ranking.rows
    ]
    main, qualification = entry_position(clock, -7), entry_position(clock, -5)
    target = inputs.qualification_player_ids[0]
    records = [notice, publication]
    for player in life.players:
        pid = player.player_id
        effective = qualification if case != "main-only" and pid == target else main
        records.append(pro_record(life, player, effective).model_dump(mode="json"))
        if pid in inputs.wild_card_player_ids:
            records.append(
                action(
                    player, life, qualification, notice, "definitive_wc", publication
                )
            )
        else:
            records.append(action(player, life, main, notice))
            if pid == target and case == "late-with-second-entry":
                records.append(
                    action(
                        player,
                        life,
                        qualification,
                        notice,
                        "qualification",
                        publication,
                    )
                )
    apply_history(root, records)
    _, request = reviewed(server, url, timing)
    code, result = _request("POST", url + "/confirm", request)
    assert code == 200, result
    save_packages(server)


def _plan(revision, inputs, play):
    # Historical Draw generation is separate. Supply the frozen replay input,
    # including both historical fingerprints, and generate the actual bracket.
    packages = load_saved_run_package_state(revision.payload, **SCOPE)
    entity = next(e for e in packages.entities if e.source_entity_id == EVENT)
    binding = confirmed_binding(packages, entity, play)
    event = CalendarPackageRunAdapter.project_calendar(
        packages, package_id=PACKAGE
    ).calendar.events[0]
    inputs = inputs.model_copy(
        update={
            "ranking_snapshot_fingerprint": binding.publication.fingerprint,
            "tournament_ranking_authority_fingerprint": binding.fingerprint,
        }
    )
    draw = TournamentDrawAuthorityBuilder.build(
        draw_input=inputs, command_id="historical-draw"
    )
    return freeze_knockout_feeder_plan(
        source=fax.package_draw(event, inputs, draw, state=packages),
        source_saved_revision_id=revision.revision_id,
        source_saved_content_hash=revision.content_hash,
        calendar=play.calendar,
    )


@pytest.mark.parametrize(
    "case", ["main-only", "pro-only-at-q", "late-with-second-entry"]
)
def test_adopt_saved_draw_main_applicant_below_cut(
    tmp_path, fax_source, monkeypatch, case
):
    _v87(monkeypatch, min_age=26, max_age=30)
    path = tmp_path / "adoption.db"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repo, _ = setup(server, RunCalendar(61, 37, 2000, 3), count=40)
        event = _calendar(repo, fax_source)
        service = CalendarTourService(repo)
        with repo._session_factory() as session:
            _, state, _ = service._context(session, "run", "branch")
            life = get_lifecycle(session, **SCOPE, week=state.week)
        players = tuple(p.player_id for p in life.players)
        monkeypatch.setattr(fax, "PLAYERS", players)
        ranking = fax.ranking_snapshot(players)
        inputs = fax.in_memory_input(event, ranking)
        _history(server, life, inputs, ranking, case)
        with repo._session_factory() as session:
            ctx, state, _ = service._context(session, "run", "branch")
        play = entry_position(state.week.calendar, event.season_week - 1)
        plan = _plan(ctx[1].saved_revision, inputs, play)
        cmd = CalendarTourCommand(
            **command(inspect(server), "adopt-saved-draw", data=_adoption(plan))
        )
        before = dump(path)

        def replay():
            return service._apply(
                None,
                ctx,
                state,
                None,
                cmd,
                persist=False,
                _native_inputs=(life, None, plan),
            )

        if case != "main-only":
            with pytest.raises(ValueError, match="player-specific Turn Pro history"):
                replay()
        else:
            successor, result = replay()
            assert result["adopted_source_plan_fingerprint"] == plan.fingerprint
            assert successor.editions[-1].draw == plan.source.draw
        assert dump(path) == before
