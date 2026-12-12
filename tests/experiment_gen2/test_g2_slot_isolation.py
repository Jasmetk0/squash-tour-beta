"""EXPERIMENT — DO NOT MERGE. Two named, independently seeded L5 Runs in one process."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from shutil import copyfile
from threading import Barrier
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.application.run_container_creation_service import (
    RunContainerCreationService,
)
from beta_engine.application.run_package_service import RunPackageService
from beta_engine.application.run_working_draft_service import RunWorkingDraftService
from beta_engine.application.world_package_registry_service import (
    WorldPackageRegistryService,
)
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.calendar_global_slots import (
    CalendarEditionAuthority,
    GlobalSlot,
    GlobalTourState,
)
from beta_engine.experiment_gen2 import runtime_l2, slot_ranking
from beta_engine.experiment_gen2.l2 import L2Store, import_run_l2
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, migrate_from_l2
from scripts.experiment_gen2_season import _Driver, season_plan_edition
from tests.api.test_calendar_sporting_week_flow import weekly_command
from tests.api.test_calendar_tour_flow import command
from tests.api.test_player_generation_calendar_gate import _generation
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.application.test_run_package_review_acceptance import _ids


def _seed(server, run, seed):
    # The standard ready() fixture hardcodes "run". Build genuinely distinct
    # Saved Runs instead of renaming authenticated IDs on a copied database.
    repo = server.app.state.runtime.repository
    RunContainerCreationService(repo, _ids(run, "branch", "r0", "draft")).create_empty_run(
        display_name=run, calendar=RunCalendar(8, 1, 2030, 3)
    )
    packages = RunPackageService(repo)
    document = WorldPackageRunAdapter(WorldPackageRegistryService()).build_document("official_fax_world")
    preview = packages.preview(run_id=run, branch_id="branch", document=document)
    copied = packages.confirm(
        run_id=run,
        branch_id="branch",
        document=document,
        command_id="copy",
        expected_head_revision_id="r0",
        expected_draft_version=0,
        expected_state_fingerprint=None,
        expected_preview_fingerprint=preview.preview_fingerprint,
    )
    RunWorkingDraftService(repo, _ids("r1", "save-audit")).save(
        run_id=run, branch_id="branch", expected_draft_version=copied.draft_version
    )

    def call(path, body=None, expected=200):
        status, result = _request("GET" if body is None else "POST", server.base_url + path, body)
        assert status == expected, result
        return result

    base = f"/admin/runs/{run}/branches/branch"
    world = f"/admin/players/runs/{run}/branches/branch/initial-world"
    draft = call(f"/run-containers/{run}/branches/branch/working-draft")
    population = {
        "command_id": "population",
        "expected_saved_head": "r1",
        "expected_draft_version": draft["draft_version"],
        "expected_package_fingerprint": copied.state.fingerprint,
        "generation": _generation(target_pool_size=12, seed=seed),
        "audit_label": "Admin",
        "audit_reason": "Independent generated population for a real slot",
    }
    checked = call(world + "/calendar-adoption/preview", population)
    adopted = call(
        world + "/calendar-adoption",
        {"review": population, "expected_initial_world_fingerprint": checked["initial_world_fingerprint"]},
        201,
    )
    saved = call(
        world + "/save",
        {
            "expected_draft_version": call(world + "/save/preview")["draft_version"],
            "expected_initial_world_fingerprint": adopted["fingerprint"],
        },
        201,
    )
    health = base + "/player-health"
    checked = call(
        health + "/calendar-initial/preview",
        {
            "command_id": "health",
            "expected_saved_head": saved["saved_revision"]["revision_id"],
            "expected_draft_version": saved["working_draft"]["draft_version"],
            "expected_population_fingerprint": adopted["fingerprint"],
            "audit_label": "Admin",
            "audit_reason": "Reviewed fresh health baseline",
        },
    )
    call(
        health + "/calendar-initial",
        {"review": checked["request"], "expected_health_fingerprint": checked["health_fingerprint"]},
        201,
    )
    proof = call(health + "/save/preview")
    health_saved = call(
        health + "/save",
        {
            "expected_draft_version": proof["draft_version"],
            "expected_player_health_fingerprint": proof["health_component_fingerprint"],
        },
        201,
    )
    sport = base + "/authoritative-simulation/calendar-"
    opening = sport + "opening-knockout"
    before = call(opening)
    knockout = call(
        opening + "/simulate",
        {
            "command_id": "opening",
            "match_id": "opening",
            "expected_saved_head": health_saved["saved_revision"]["revision_id"],
            "expected_initial_world_fingerprint": before["initial_world_fingerprint"],
            "entrant_ids": before["player_ids"][:4],
            "seed": 833,
            "operator_label": "Admin",
            "audit_reason": "Play the genuine opening tournament",
        },
        201,
    )
    call(
        opening + "/save",
        {
            "expected_draft_version": call(opening + "/save/preview")["draft_version"],
            "expected_calendar_match_fingerprint": knockout["fingerprint"],
        },
        201,
    )

    def execute(url, cmd, endpoint):
        prepared = call(url + "/preview", cmd)
        return call(
            url + endpoint,
            {
                "command": cmd,
                "expected_preview_fingerprint": prepared["preview_fingerprint"],
                "explicit_confirmation": True,
            },
            201,
        )

    continuation = sport + "continuation"
    week = execute(sport + "sporting-week", weekly_command(call(continuation)), "/commit")
    call(
        continuation + "/save",
        {
            "expected_draft_version": call(continuation)["draft_version"],
            "expected_calendar_sporting_fingerprint": week["checkpoint_fingerprint"],
        },
        201,
    )
    tour = base + "/calendar-tour"
    for i in range(-1, 2):
        view = call(tour)
        if i < 0:
            cmd = command(view, "initialize")
        else:
            data = season_plan_edition({**view["state"]["week"], "week": 4}, i, seed=seed + i)
            cmd = command(view, "create-edition", name=f"add-{i}", data=data)
        execute(tour, cmd, "/execute")
        view = call(tour)
        call(
            tour + "/save",
            {
                "expected_draft_version": view["draft_version"],
                "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
            },
            201,
        )


def _watch_validation(rt):
    # Check inside validation as well as after each command, so a temporary
    # class patch restored on return cannot hide from the regression test.
    models = (GlobalTourState, GlobalSlot, CalendarEditionAuthority)
    before = [(m.model_validate_json, m.model_dump_json) for m in models]
    validate = rt._validate_tour

    def watched(*args, **kwargs):
        assert [(m.model_validate_json, m.model_dump_json) for m in models] == before
        return validate(*args, **kwargs)

    rt._validate_tour = watched


def _prepare(path, run, seed):
    source, l2, fixture = (path / f"{run}.{suffix}" for suffix in ("sqlite", "l2", "l5"))
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        _seed(server, run, seed)
    with closing(L2Store(l2, create=True)) as store:
        import_run_l2(source, store, run_id=run)
    migrate_from_l2(l2, fixture, run_id=run)
    with closing(L5Store(fixture, run_id=run)) as store, closing(L5Runtime.open(store, run, "branch")) as rt:
        _watch_validation(rt)
        d = _Driver.__new__(_Driver)
        d.rt, d.counter, d.sport = rt, store.revision_numbering(), False
        d.args, d.write = SimpleNamespace(size=4, editions=2), lambda record: None
        for _ in range(3):
            assert d.play_week()
        d.enter_due_editions(rt.cp.week.model_dump(mode="json"))
        assert rt.state.rankings[-1].rows
    return fixture


def _play(path, run, enabled, barrier=None):
    original = GlobalSlot.model_validate_json, CalendarEditionAuthority.model_validate_json
    with closing(L5Store(path, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, "branch")) as rt:
            _watch_validation(rt)
            rt.slot_ranking = enabled
            cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), "next-slot"))
            if barrier:
                barrier.wait(timeout=60)
            preview, slot = rt.preview(cmd)
            assert slot.run_id == run
            left, right = [v.ranking_authority.ranking_snapshot for v in slot.authorities]
            assert left.rows and (left.rows is right.rows) == enabled
            assert left.run_calendar is not right.run_calendar
            raw = slot.model_dump_json()
            decoder = slot_ranking.SlotDecoder()
            if barrier:
                barrier.wait(timeout=60)
            checked = decoder(GlobalSlot, raw) if enabled else GlobalSlot.model_validate_json(raw)
            assert checked.model_dump_json() == raw
            a, b = [v.ranking_authority.ranking_snapshot for v in checked.authorities]
            assert a.run_id == b.run_id == run and (a.rows is b.rows) == enabled
            if enabled:
                damaged = json.loads(raw)
                last = damaged["authorities"][-1]["ranking_authority"]["ranking_snapshot"]
                last["rows"][0]["points"] = -1
                with pytest.raises(ValidationError):
                    decoder(GlobalSlot, json.dumps(damaged))
                assert decoder(GlobalSlot, raw).model_dump_json() == raw
            if barrier:
                barrier.wait(timeout=60)
            request = {
                "command": cmd.model_dump(mode="json"),
                "explicit_confirmation": True,
                "expected_preview_fingerprint": preview["preview_fingerprint"],
            }
            with pytest.raises(ValueError, match="stale"):
                rt.execute({**request, "expected_preview_fingerprint": "0" * 64})
            result = rt.execute(request)
            assert rt.execute(request) == result
            rt.save("after-slot")
            expected = rt.cp_fp, rt.tour_fingerprint, rt.head_root
        with closing(L5Runtime.open(store, run, "branch")) as reopened:
            assert (reopened.cp_fp, reopened.tour_fingerprint, reopened.head_root) == expected
        assert original == (GlobalSlot.model_validate_json, CalendarEditionAuthority.model_validate_json)
        return a.fingerprint, raw, result, expected


def _parallel_checkpoint_decode(text, run, barrier):
    from beta_engine.domain.replay_scope import active_memo
    from beta_engine.experiment_gen2.checkpoint_ranking import validate_event
    from beta_engine.experiment_gen2.runtime_l5 import _tagged_event_adapter

    # Hold both private scopes live at the same time, with different Run IDs.
    def decode(payload):
        barrier.wait(timeout=60)
        slot = _tagged_event_adapter().validate_json(payload)
        memo = active_memo()
        barrier.wait(timeout=60)
        entries = list(memo["identity"].values())
        assert len(entries) == 2 * len(slot.authorities)
        assert all(obj.run_id == run and obj.fingerprint == digest for obj, digest in entries)
        return slot

    before = GlobalSlot.model_validate_json, CalendarEditionAuthority.model_validate_json
    result = validate_event(SimpleNamespace(validate_json=decode), text)
    assert active_memo() is None
    assert (GlobalSlot.model_validate_json, CalendarEditionAuthority.model_validate_json) == before
    assert result.run_id == run and result.model_dump_json() == text
    return result.authorities[0].ranking_authority.ranking_snapshot.fingerprint


@pytest.mark.smoke
def test_two_live_l5_runs_keep_command_decoders_and_rankings_private(tmp_path, monkeypatch):
    for flag in ("G2_L5", "G2_K27", "G2_INCR", "G2_SHARE"):
        monkeypatch.setenv(flag, "1")
    monkeypatch.setenv("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "saved_v2")
    monkeypatch.setenv("BETA_ENGINE_MATCH_WORKERS", "0")
    monkeypatch.setattr(runtime_l2, "INCR", True)
    monkeypatch.setattr(runtime_l2, "SHARE", True)
    fixtures = {name: _prepare(tmp_path, name, seed) for name, seed in (("red", 802), ("blue", 803))}
    # Default suite retains D. The tagged suite compares serial G to concurrent H.
    monkeypatch.setenv("G2_CP_RANKING", "0")

    def play(label, name, enabled, barrier=None):
        db = copyfile(fixtures[name], tmp_path / f"{name}-{label}.sqlite")
        return _play(db, name, enabled, barrier)

    controls = {name: play("serial", name, False) for name in fixtures}
    assert controls["red"][0] != controls["blue"][0]
    monkeypatch.setenv("G2_CP_RANKING", "1")
    with ThreadPoolExecutor(max_workers=2) as pool:
        overlap = Barrier(2)
        opened = {name: pool.submit(_parallel_checkpoint_decode, controls[name][1], name, overlap)
                  for name in fixtures}
        assert {k: v.result() for k, v in opened.items()} == {k: v[0] for k, v in controls.items()}
        for i, flags in enumerate(((False, True), (True, False), (True, True))):
            barrier = Barrier(2)
            pair = {
                name: pool.submit(play, i, name, flag, barrier) for name, flag in zip(fixtures, flags, strict=True)
            }
            assert {name: job.result() for name, job in pair.items()} == controls
