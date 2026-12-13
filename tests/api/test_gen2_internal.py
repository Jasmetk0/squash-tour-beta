"""Internal Gen II handoff from an ordinary Gen I native Run, over real HTTP and SQLite."""

from contextlib import contextmanager
import hashlib
import subprocess
import sys
import time

import pytest

from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, execute, inspect
from tests.api.test_saved_revision_history_api import ApiServer, _free_port, _request

pytestmark = pytest.mark.smoke
TOUR = "/admin/runs/run/branches/branch/calendar-tour"


def invoke(*args):
    return [sys.executable, "-m", "beta_engine.experiment_gen2.internal", *map(str, args)]


@contextmanager
def serve(database, *options):
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    child = subprocess.Popen(invoke("serve", database, "--port", port, *options))
    try:
        until = time.monotonic() + 40
        while time.monotonic() < until and child.poll() is None:
            try:
                status, body = _request("GET", base + "/health")
            except OSError:
                time.sleep(0.1)
            else:
                assert status == 200 and body["status"] == "ok"
                break
        else:
            raise RuntimeError(f"Internal engine failed to start (exit {child.poll()})")
        yield base, body
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def call(method, url, expected, body=None):
    status, result = _request(method, url, body)
    assert status == expected, (method, url, status, result)
    return result


def gen2_save(url, view):
    return call("POST", url + "/save", 201, {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    })["saved_revision"]["revision_id"]


def test_internal_gen2_migration_play_replay_and_gen1_fallback(tmp_path):
    source, gen2, reference = (tmp_path / name for name in ("source.sqlite", "gen2.sqlite", "reference.sqlite"))
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        ready(server)
        before = inspect(server)
        assert before["saved"] and len(before["players"]) == 8
    original = hashlib.sha256(source.read_bytes()).hexdigest()
    copy_database(source, reference)

    with ApiServer(database_url=f"sqlite:///{reference}") as stock:
        expected, _ = execute(stock, command(inspect(stock), "next-slot", name="same-first-slot"))
        stock_view = inspect(stock)
        skipped = tmp_path / "dirty.sqlite"
        failed = subprocess.run(invoke("migrate", reference, skipped, "--run", "run", "--branch",
                                      "branch", "--saved-head", before["saved_head_revision_id"]),
                                text=True, capture_output=True, timeout=60)
        assert failed.returncode and "exact clean Saved" in failed.stderr and not skipped.exists()

    subprocess.run(invoke("migrate", source, gen2, "--run", "run", "--branch", "branch",
                          "--saved-head", before["saved_head_revision_id"]), check=True, timeout=120)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original
    _compare_independent_stores(gen2, tmp_path)
    refused = subprocess.run(invoke("serve", source, "--run", "run", "--branch", "branch"),
                             text=True, capture_output=True, timeout=40)
    assert refused.returncode and "separately migrated" in refused.stderr
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original

    with serve(gen2, "--run", "run", "--branch", "branch", "--slot-workers", 2,
               "--share-ranking") as (base, health):
        assert health["engine"] == "gen2"
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved"] and current["saved_head_revision_id"] == before["saved_head_revision_id"]
        assert current["checkpoint_fingerprint"] == before["checkpoint_fingerprint"]
        cmd = command(current, "next-slot", name="same-first-slot")
        preview = call("POST", url + "/preview", 200, cmd)
        request = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        call("POST", url + "/execute", 409, dict(request, expected_preview_fingerprint="0" * 64))
        assert call("GET", url, 200) == current
        result = call("POST", url + "/execute", 201, request)
        assert result == expected and result["impact"]["selected_match_ids"]
        assert call("POST", url + "/execute", 201, request) == result
        live = call("GET", url, 200)
        assert not live["saved"] and live["checkpoint_fingerprint"] == stock_view["checkpoint_fingerprint"]
        with serve(gen2, "--run", "run", "--branch", "branch") as (competing, _):
            competing_url = competing + TOUR
            recovered = call("GET", competing_url, 200)
            assert recovered["checkpoint_fingerprint"] == live["checkpoint_fingerprint"]
            assert not recovered["saved"]
            second = command(recovered, "next-slot", name="concurrent-second-slot")
            preview = call("POST", competing_url + "/preview", 200, second)
            second_request = {
                "command": second,
                "expected_preview_fingerprint": preview["preview_fingerprint"],
                "explicit_confirmation": True,
            }
            second_result = call("POST", competing_url + "/execute", 201, second_request)
            assert second_result["impact"]["selected_match_ids"]
            latest = call("GET", competing_url, 200)

            status, rejection = _request("POST", url + "/save", {
                "expected_draft_version": live["draft_version"],
                "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
            })
            assert status == 409, "A stale writer must not erase the competing journal"
            assert "journal changed" in str(rejection)
            assert call("GET", competing_url, 200) == latest
            new_head = gen2_save(competing_url, latest)

        call("GET", base + TOUR.replace("/branch/", "/foreign/"), 404)

    with serve(gen2, "--run", "run", "--branch", "branch") as (base, _):
        url = base + TOUR
        saved = call("GET", url, 200)
        assert saved["saved"] and saved["saved_head_revision_id"] == new_head
        assert saved["checkpoint_fingerprint"] == latest["checkpoint_fingerprint"]
        assert call("POST", url + "/execute", 201, request) == expected
        assert call("POST", url + "/execute", 201, second_request) == second_result

    with serve(source, "--engine", "gen1") as (base, _):
        reference_view = call("GET", base + TOUR, 200)
        assert reference_view == before
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original

    audit = subprocess.run(invoke("audit", gen2, "--run", "run", "--branch", "branch"),
                           check=True, capture_output=True, text=True, timeout=120)
    assert '"steps": 2' in audit.stdout


@pytest.fixture(scope="module")
def native_slot(prepared_slots, tmp_path_factory):
    from sqlalchemy import text

    from beta_engine.application.calendar_global_slot_service import prepare_global_slot
    from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourService

    source = tmp_path_factory.mktemp("slot-workers") / "source.db"
    copy_database(prepared_slots, source)
    with ApiServer(database_url=f"sqlite:///{source}") as server:
        repository = server.app.state.runtime.repository
        request = CalendarTourCommand.model_validate(command(inspect(server), "next-slot"))
        with repository._session_factory() as session:
            session.execute(text("BEGIN"))
            context, state, signed = CalendarTourService(repository)._context(session, "run", "branch")
            slot, _ = prepare_global_slot(session, context, state, request, signed=signed)
    assert len(slot.authorities) == 2 and len(slot.remaining) == 4
    return slot


@pytest.mark.pr_critical
def test_command_ranking_decoder_checks_bindings_and_separates_mutable_calendars(native_slot):
    import json
    from pydantic import ValidationError

    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
    from beta_engine.experiment_gen2.slot_ranking import SlotDecoder

    wire = native_slot.model_dump_json()
    decode = SlotDecoder()
    slot = decode(GlobalSlot, wire)
    assert slot.model_dump_json() == wire
    a, b = [item.ranking_authority.ranking_snapshot for item in slot.authorities]
    assert a.rows is b.rows and a.run_calendar is not b.run_calendar
    other = SlotDecoder()(GlobalSlot, wire).authorities[0].ranking_authority.ranking_snapshot
    assert a.run_calendar is not other.run_calendar
    if a.rows:
        assert a.rows is not other.rows
    damaged = json.loads(wire)
    binding = damaged["authorities"][-1]["ranking_authority"]
    binding["run_id"] = "another-run"
    with pytest.raises(ValidationError):
        decode(GlobalSlot, json.dumps(damaged))
    binding["run_id"] = slot.run_id
    binding["ranking_snapshot"]["input_fingerprint"] = "invalid"
    with pytest.raises(ValidationError):
        decode(GlobalSlot, json.dumps(damaged))
    assert decode(GlobalSlot, wire).model_dump_json() == wire


@pytest.mark.pr_critical
def test_full_and_compact_workers_preserve_every_match_byte_and_parent_scope(native_slot):
    from contextlib import closing

    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
    from beta_engine.experiment_gen2.parallel_slots import SlotPool, SlotWorkerInput, _validated_match

    slot = native_slot
    items = slot.remaining
    expected = tuple(calculate_match(slot, item).model_dump_json() for item in items)
    compact = SlotWorkerInput.from_slot(slot, items[::2])
    assert compact.snapshot_fingerprint == slot.snapshot_fingerprint
    assert {p.player_id for p in compact.players} == {p.player_id for i in items[::2] for p in i.projections}
    sizes = {}
    for mode in ("full", "compact"):
        with closing(SlotPool(2, worker_input=mode)) as pool:
            received = pool.compute(slot, items)
            assert tuple(match.model_dump_json() for match in received) == expected
            assert pool.stats["parent_fallback"] == pool.stats["restarts"] == 0
            assert pool.stats["worker_cpu_seconds"] > 0
            sizes[mode] = pool.stats["input_transfer_bytes"]
    assert 0 < sizes["compact"] < sizes["full"]
    with pytest.raises(ValueError, match="frozen slot inputs"):
        _validated_match(slot.model_copy(update={"run_id": "foreign"}), items[0], expected[0])
    with pytest.raises(ValueError, match="frozen slot inputs"):
        _validated_match(slot, items[1], expected[0])

    # The v2 and v3 anchor hash uses the same domain for a best-of-five match.
    # A well-formed v3 reply must still be rejected for this v2 slot.
    original = "calendar_continuation_match.v2"
    assert original in expected[0]
    swapped = expected[0].replace(original, "calendar_continuation_match.v3", 1)
    with pytest.raises(ValueError, match="frozen slot inputs"):
        _validated_match(slot, items[0], swapped)


@pytest.mark.pr_critical
def test_broken_pool_replays_the_same_seeds_before_parent_fallback(native_slot, monkeypatch):
    from concurrent.futures.process import BrokenProcessPool

    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
    from beta_engine.experiment_gen2.parallel_slots import SlotPool

    attempts = []

    def interrupted(batches):
        attempts.append(tuple(wire for _, wire in batches))
        raise BrokenProcessPool("worker exited")

    pool = SlotPool(2)
    monkeypatch.setattr(pool, "_dispatch", interrupted)
    items = native_slot.remaining
    actual = pool.compute(native_slot, items)
    assert len(attempts) == 2 and attempts[0] == attempts[1]
    assert pool.stats["restarts"] == 1 and pool.stats["parent_fallback"] == len(items)
    assert actual == tuple(calculate_match(native_slot, item) for item in items)


def _compare_independent_stores(source, tmp_path):
    """Same Run and command IDs in independently progressing SQLite copies."""
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import closing
    from threading import Barrier

    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    def play(label, action, share, barrier=None):
        database = tmp_path / f"{label}-{action}.sqlite"
        copy_database(source, database)
        with closing(L5Store(database, run_id="run")) as store:
            with closing(L5Runtime.open(store, "run", "branch")) as rt:
                rt.slot_ranking = share
                cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), action, name="same-id"))
                if barrier:
                    barrier.wait(timeout=60)
                preview = rt.preview(cmd)[0]
                request = {
                    "command": cmd.model_dump(mode="json"),
                    "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True,
                }
                if barrier:
                    barrier.wait(timeout=60)
                result = rt.execute(request)
                assert rt.execute(request) == result
                rt.save("same-revision")
                expected = rt.cp_fp, rt.tour_fingerprint, rt.head_root
            with closing(L5Runtime.open(store, "run", "branch")) as reopened:
                assert (reopened.cp_fp, reopened.tour_fingerprint, reopened.head_root) == expected
        return preview, result, expected

    with pytest.MonkeyPatch.context() as patch:
        for name in ("G2_L5", "G2_K27", "G2_SHARE", "G2_INCR"):
            patch.setenv(name, "1")
        patch.setattr(runtime_l2, "INCR", True)
        patch.setattr(runtime_l2, "SHARE", True)
        actions = ("next-match", "next-slot")
        serial = {action: play("serial", action, False) for action in actions}
        assert serial["next-match"][2] != serial["next-slot"][2]
        barrier = Barrier(2)
        with ThreadPoolExecutor(max_workers=2) as threads:
            jobs = {action: threads.submit(play, "parallel", action, True, barrier) for action in actions}
            assert {action: job.result() for action, job in jobs.items()} == serial


@pytest.mark.pr_critical
def test_verified_result_composition_rejects_mutation_and_wrong_ownership(native_slot):
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.parallel_slots import _validated_match
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    slot = native_slot
    owner = SimpleNamespace(run_id=slot.run_id, branch_id=slot.branch_id)
    stats = {}
    encoding = SlotEncoding(owner, stats)
    played = []
    for item in slot.remaining:
        wire = calculate_match(slot, item).model_dump_json()
        played.append(_validated_match(slot, item, wire, encoding))
    event = slot.model_copy(update={"accepted": tuple(played)})
    reference = u_text(event.model_dump(mode="json"))
    assert encoding.compose(owner, event) == reference
    assert encoding.compose(owner, event) == reference
    assert stats == {"composed_slots": 2, "reused_results": 2 * len(played)}

    # Matching Run/Branch names cannot transfer ownership across executions.
    assert encoding.compose(SimpleNamespace(**vars(owner)), event) is None
    assert SlotEncoding(owner, {}).compose(owner, event) is None
    for field in ("run_id", "branch_id"):
        assert encoding.compose(owner, event.model_copy(update={field: "foreign"})) is None
    assert encoding.compose(owner, event.model_copy(update={"accepted": (played[0].model_copy(),)})) is None
    bad = SlotEncoding(owner, {})
    original_body = played[0].result.model_dump(mode="json")
    original_bytes = u_text(original_body).encode()
    bad.capture(played[0], (original_body, b"{}"))
    assert bad.compose(owner, event.model_copy(update={"accepted": (played[0],)})) is None
    bounded = SlotEncoding(owner, {})
    bounded.remaining = 1
    bounded.capture(played[0], (original_body, original_bytes))
    assert not bounded.entries

    # The outer Pydantic model is frozen, its nested set scores are mutable.
    target = played[0].result.sets[0]
    target.winner_games += 1
    assert u_text(event.model_dump(mode="json")) != reference
    assert encoding.compose(owner, event) is None
    delayed = SlotEncoding(owner, {})
    delayed.capture(played[0], (original_body, original_bytes))
    assert delayed.compose(owner, event.model_copy(update={"accepted": (played[0],)})) is None
    target.winner_games -= 1
    assert encoding.compose(owner, event) == reference
    changed = event.model_copy(update={"number": event.number + 1})
    assert encoding.compose(owner, changed) == u_text(changed.model_dump(mode="json"))


@pytest.mark.pr_critical
@pytest.mark.parametrize("workers", [False, True])
def test_result_encoding_lifetime_covers_execute_and_cleans_up_on_error(workers):
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _STEP_LOCK

    # Exercise Execute's early conflict path before it reaches any database I/O.
    rt = object.__new__(L5Runtime)
    rt.reuse_result_bytes = True
    rt.store = SimpleNamespace(slot_pool=SimpleNamespace(stats={}) if workers else None,
                               serial_encoding_stats={})
    rt._slot_encoding = None
    observed = []

    def competing_step():
        acquired = _STEP_LOCK.acquire(blocking=False)
        if acquired:
            _STEP_LOCK.release()
        return acquired

    def reject_stale_head():
        encoding = rt._slot_encoding
        assert encoding.owner is rt
        assert not threads.submit(competing_step).result(timeout=10)
        encoding.entries[1] = object()
        observed.append(encoding)
        raise ValueError("stale head")

    rt._check_head = reject_stale_head
    with ThreadPoolExecutor(max_workers=1) as threads:
        for _ in range(2):
            with pytest.raises(ValueError, match="stale head"):
                rt.execute({})
            assert rt._slot_encoding is None and not observed[-1].entries
            assert threads.submit(competing_step).result(timeout=10)
    assert observed[0] is not observed[1]


@pytest.mark.pr_critical
def test_serial_encoding_preserves_order_and_requires_complete_evidence(native_slot):
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    slot = native_slot
    owner = SimpleNamespace(run_id=slot.run_id, branch_id=slot.branch_id)
    evidence = SlotEncoding(owner, {})
    items = tuple(reversed(slot.remaining))
    expected = tuple(calculate_match(slot, item) for item in items)
    observed = evidence.compute_serial(slot, items)
    assert [m.model_dump_json() for m in observed] == [m.model_dump_json() for m in expected]
    event = slot.model_copy(update={"accepted": observed})
    assert evidence.compose(owner, event) == u_text(event.model_dump(mode="json"))
    assert evidence.stats == {"composed_slots": 1, "reused_results": len(items)}
    # Previously accepted matches must never borrow a same-ID entry.
    partial = event.model_copy(update={"accepted": (expected[0], *observed[1:])})
    assert evidence.compose(owner, partial) is None
    observed[-1].result.sets[0].winner_games += 1
    assert evidence.compose(owner, event) is None
    assert evidence.stats["composed_slots"] == 1
