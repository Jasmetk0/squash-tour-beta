"""Internal Gen II handoff from an ordinary Gen I native Run, over real HTTP and SQLite."""

import hashlib
import json
import os
import stat
import subprocess
import sys

import pytest

from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.gen2_http import call, gen2_save, invoke, serve

pytestmark = pytest.mark.smoke
TOUR = "/admin/runs/run/branches/branch/calendar-tour"


@pytest.mark.pr_critical
@pytest.mark.parametrize("action", ["prepare-staged-fork", "prepare-native-chain-next-slot"])
def test_internal_fork_reports_only_to_new_local_file(action, tmp_path, monkeypatch, capsys):
    from beta_engine.experiment_gen2 import internal, native_fork_chain, native_fork_staging

    command_file = tmp_path / "command.json"
    command_file.write_text("{}", encoding="utf-8")
    args = [
        "internal", action, str(tmp_path / "store.sqlite"), "--run", "run", "--branch", "branch",
        "--saved-head", "head", "--source-content-hash", "hash", "--root", "root",
        "--command-file", str(command_file),
    ]
    if action == "prepare-staged-fork":
        module, fn = native_fork_staging, "prepare_staged_next_match"
    else:
        module, fn = native_fork_chain, "prepare_native_chain_next_slot"
        args += ["--current-saved-head", "head", "--current-saved-root", "root"]

    report = {"result": {"participant_identities": {"p": {"name": "Private player", "country_code": "ZZ"}}}}
    calls = []

    def prepare(*args, **kwargs):
        calls.append(True)
        return report

    monkeypatch.setattr(internal, "configure_internal_runtime", lambda: None)
    monkeypatch.setattr(module, fn, prepare)
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as missing:
        internal.main()
    assert missing.value.code == 2 and "--report-file" in capsys.readouterr().err
    assert not calls

    path = tmp_path / "private.json"
    path.write_text("keep", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", [*args, "--report-file", str(path)])
    with pytest.raises(SystemExit) as existing:
        internal.main()
    assert existing.value.code == 2
    assert capsys.readouterr().out == "" and not calls
    assert path.read_text(encoding="utf-8") == "keep"

    path.unlink()
    internal.main()
    assert capsys.readouterr() == ("", "")
    assert json.loads(path.read_text(encoding="utf-8")) == report
    if os.name == "posix":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_internal_gen2_migration_play_replay_and_gen1_fallback(tmp_path, prepared_slots_w52, monkeypatch):
    # Matches of a child arrive finished, so there is no result text of this process to reuse.
    monkeypatch.delenv("SQUASH_GEN2_MATCH_WORKERS", raising=False)
    source, gen2, reference = (tmp_path / name for name in ("source.sqlite", "gen2.sqlite", "reference.sqlite"))
    seed, before = prepared_slots_w52
    assert before["saved"] and len(before["players"]) == 8
    copy_database(seed, source)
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

    with serve(gen2, "--run", "run", "--branch", "branch") as (base, health):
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
            assert latest["saved_head_revision_id"] == live["saved_head_revision_id"]
            assert latest["draft_version"] != live["draft_version"]
            assert "journal changed" in str(call("GET", url, 409))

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


def _compare_independent_stores(source, tmp_path):
    """Same Run and command IDs in independently progressing SQLite copies."""
    from concurrent.futures import ThreadPoolExecutor
    from contextlib import closing
    from threading import Barrier

    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2 import runtime_l2
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    def play(label, action, enabled, barrier=None):
        database = tmp_path / f"{label}-{action}.sqlite"
        copy_database(source, database)
        with closing(L5Store(database, run_id="run")) as store:
            with closing(L5Runtime.open(store, "run", "branch")) as rt:
                rt.reuse_result_bytes = enabled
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
                assert rt._slot_encoding is None and not store.serial_encoding_stats
                if label == "corrupt":
                    _reject_changed_slot_before_journal(rt, request)
                    return None
                result = rt.execute(request)
                assert rt._slot_encoding is None
                seen = store.serial_encoding_stats.copy()
                assert bool(seen.get("reused_results")) == (enabled and action == "next-slot")
                assert rt.execute(request) == result
                assert rt._slot_encoding is None and store.serial_encoding_stats == seen
                rt.save("same-revision")
                expected = rt.cp_fp, rt.tour_fingerprint, rt.head_root
            with closing(L5Runtime.open(store, "run", "branch")) as reopened:
                assert (reopened.cp_fp, reopened.tour_fingerprint, reopened.head_root) == expected
        return preview, result, expected

    with pytest.MonkeyPatch.context() as patch:
        for name in ("G2_L5", "G2_K27", "G2_SHARE", "G2_INCR"):
            patch.setenv(name, "1")
        # The native writer reports into the same counters; an earlier test may have left it on.
        patch.delenv("G2_CPP_CANONICAL", raising=False)
        patch.delenv("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", raising=False)  # its proof needs that writer
        patch.setattr(runtime_l2, "INCR", True)
        patch.setattr(runtime_l2, "SHARE", True)
        actions = ("next-match", "next-slot")
        serial = {action: play("serial", action, False) for action in actions}
        assert serial["next-match"][2] != serial["next-slot"][2]
        play("corrupt", "next-slot", True)
        _check_partial_slot_failures(source, tmp_path)
        barrier = Barrier(3)
        with ThreadPoolExecutor(max_workers=3) as threads:
            jobs = {action: threads.submit(play, "parallel", action, True, barrier) for action in actions}
            twin = threads.submit(play, "independent", "next-slot", True, barrier)
            assert {action: job.result() for action, job in jobs.items()} == serial
            assert twin.result() == serial["next-slot"]


def _check_partial_slot_failures(source, tmp_path):
    """Use a fresh store for each profile and retry the original reviewed action."""
    from contextlib import closing

    from beta_engine.application.calendar_tour_service import CalendarTourCommand
    from beta_engine.experiment_gen2 import slot_encoding
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    def request_for(rt, action, name):
        cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), action, name=name))
        return {
            "command": cmd.model_dump(mode="json"),
            "expected_preview_fingerprint": rt.preview(cmd)[0]["preview_fingerprint"],
            "explicit_confirmation": True,
        }

    for index, (action, partial, reuse) in enumerate((
        ("next-match", False, True), ("next-match", False, False),
        ("next-slot", False, False), ("next-slot", False, True),
        ("next-slot", True, True), ("next-match", True, True),
    )):
        database = tmp_path / f"slot-check-{index}.sqlite"
        copy_database(source, database)
        with closing(L5Store(database)) as store, closing(L5Runtime.open(store, "run", "branch")) as rt:
            rt.reuse_result_bytes = reuse
            if partial:
                rt.execute(request_for(rt, "next-match", "first"))
                rt.save("partial")
            request = request_for(rt, action, "check")
            with pytest.MonkeyPatch.context() as patch:
                patch.setattr(slot_encoding, "_MAX_BYTES", 1)
                _reject_changed_slot_before_journal(rt, request)
                result = rt.execute(request)
                assert rt.execute(request) == result and len(rt.pending) == 1
                assert not store.serial_encoding_stats.get("reused_results")
            rt.save("checked")
            expected = rt.cp_fp, rt.tour_fingerprint, rt.head_root
        with closing(L5Store(database)) as store, closing(L5Runtime.open(store, "run", "branch")) as rt:
            assert (rt.cp_fp, rt.tour_fingerprint, rt.head_root) == expected


def _reject_changed_slot_before_journal(rt, request):
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    original = rt._apply_slot
    before = rt.head_id, rt.head_root
    observed = []

    def corrupt(*args, **kwargs):
        planned, result, successor = original(*args, **kwargs)
        event = successor.events[-1]
        assert event is rt._slot_encoding.checkpoint_event
        observed.append(id(event))
        selected = result["impact"]["selected_match_ids"]
        match = next(m for m in event.accepted if m.match_id in selected)
        match.result.sets[0].winner_games += 1
        return planned, result, successor

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rt, "_apply_slot", corrupt)
        with pytest.raises(G2IntegrityError, match="Slot content changed"):
            rt.execute(request)
    assert rt._slot_encoding is None and not rt.pending and observed[0] not in rt._digests
    assert tuple(rt.store.branch_head("run", "branch")) == before
    assert rt.store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)


@pytest.fixture(scope="module")
def native_slot(prepared_slots, tmp_path_factory):
    from sqlalchemy import text

    from beta_engine.application.calendar_global_slot_service import prepare_global_slot
    from beta_engine.application.calendar_tour_service import CalendarTourCommand, CalendarTourService

    source = tmp_path_factory.mktemp("serial-evidence") / "source.db"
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
def test_serial_result_bytes_are_exact_and_scoped(native_slot):
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding

    slot = native_slot
    owner = SimpleNamespace(run_id=slot.run_id, branch_id=slot.branch_id)
    stats = {}
    encoding = SlotEncoding(owner, stats)
    played = tuple(calculate_match(slot, item, _observe_match=encoding.capture)
                   for item in reversed(slot.remaining))
    standard = tuple(calculate_match(slot, item) for item in slot.remaining)
    assert [m.model_dump_json() for m in played] == [m.model_dump_json() for m in reversed(standard)]
    event = slot.model_copy(update={"accepted": played})
    reference = u_text(event.model_dump(mode="json"))
    assert encoding.compose(owner, event) == reference
    assert encoding.compose(owner, event) == reference
    assert stats == {"composed_slots": 2, "reused_results": 2 * len(played)}

    assert encoding.compose(SimpleNamespace(**vars(owner)), event) is None
    for field in ("run_id", "branch_id"):
        assert encoding.compose(owner, event.model_copy(update={field: "foreign"})) is None
    mixed = event.model_copy(update={"accepted": (standard[-1], *played[1:])})
    assert encoding.compose(owner, mixed) is None
    changed = event.model_copy(update={"number": event.number + 1})
    assert encoding.compose(owner, changed) == u_text(changed.model_dump(mode="json"))

    key = id(played[0])
    entry = encoding.entries[key]
    encoding.entries[key] = entry._replace(encoded=b"{}")
    assert encoding.compose(owner, event) is None
    encoding.entries[key] = entry
    snapshot = played[0].result.model_dump(mode="json")
    bounded = SlotEncoding(owner, {})
    bounded.remaining = 1
    bounded.capture(played[0], (snapshot, entry.encoded))
    assert not bounded.entries

    # Both subsequent mutation and mutation before capture must miss the guard.
    target = played[0].result.sets[0]
    target.winner_games += 1
    assert u_text(event.model_dump(mode="json")) != reference
    assert encoding.compose(owner, event) is None
    delayed = SlotEncoding(owner, {})
    delayed.capture(played[0], (snapshot, entry.encoded))
    assert delayed.compose(owner, event.model_copy(update={"accepted": (played[0],)})) is None
    target.winner_games -= 1
    assert encoding.compose(owner, event) == reference
    encoding.clear()
    assert encoding.compose(owner, event) is None
    assert not encoding.entries and encoding.owner is None


@pytest.fixture
def model_writer_scope():
    from beta_engine.experiment_gen2.model_encoding import ModelEncoder
    from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer

    native = pytest.importorskip("beta_engine.experiment_gen2._g2_canonical")
    if getattr(native, "MODEL_API", None) != 1:
        pytest.skip("This build has no model encoder")
    with active_writer(LocalWriter(lambda _: None, False, {}, ModelEncoder(native))):
        yield


def _changed_record(slot, index):
    """The slot as a later one would freeze it: one record differs."""
    players = list(slot.players)
    players[index] = players[index].model_copy(update={"current_form": players[index].current_form ^ 1})
    return slot.model_copy(update={"players": tuple(players)})


@pytest.mark.pr_critical
@pytest.mark.parametrize("verify", (False, True))
def test_a_slot_decodes_only_new_records_and_keeps_every_other(native_slot, model_writer_scope, monkeypatch, verify):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.tournaments.inspection_inputs import DrawPlans, inspection_inputs

    decoded = []
    original = slots.KnownSlotRoster.complete
    monkeypatch.setattr(slots.KnownSlotRoster, "complete", lambda self, players: (
        decoded.append(len(players)), original(self, players))[1])
    reference = slots.GlobalSlot.model_validate_json(native_slot.model_dump_json())
    memo = DrawPlans(verify=verify)
    with inspection_inputs(draw_plans=memo):
        first = slots._validated_slot(native_slot)
        same = slots._validated_slot(native_slot)
        changed = _changed_record(native_slot, 1)
        later = slots._validated_slot(changed)
    assert first == same == reference and first.model_dump_json() == same.model_dump_json()
    assert all(a is b for a, b in zip(first.players, same.players, strict=True))
    assert later == slots.GlobalSlot.model_validate_json(changed.model_dump_json()) != reference
    assert [a is b for a, b in zip(first.players, later.players, strict=True)].count(False) == 1
    assert decoded == [0, 1]
    # Without the memo of a runtime every record is decoded, as before.
    assert slots._validated_slot(native_slot).players[0] is not first.players[0]


@pytest.mark.pr_critical
def test_a_remembered_record_changed_in_memory_is_never_used(native_slot, model_writer_scope):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.tournaments.inspection_inputs import DrawPlans, inspection_inputs

    memo = DrawPlans()
    with inspection_inputs(draw_plans=memo):
        first = slots._validated_slot(native_slot)
        first.players[0].__dict__["current_form"] ^= 1
        again = slots._validated_slot(native_slot)
        assert again == native_slot != first and again.players[1] is not first.players[1]
        # A memo that answers with foreign records is caught by the texts of the result.
        memo.remember_roster(memo._roster[0], first.players)
        memo.roster = lambda count, write: memo._roster
        with pytest.raises(ValueError, match="differ from their frozen source"):
            slots._validated_slot(native_slot)


@pytest.mark.pr_critical
def test_a_slot_with_missing_records_or_an_invalid_new_one_is_rejected(native_slot, model_writer_scope):
    from beta_engine.domain.tournaments import calendar_global_slots as slots
    from beta_engine.domain.tournaments.inspection_inputs import DrawPlans, inspection_inputs

    with pytest.raises(ValueError, match="other records than its known roster needs"):
        slots.GlobalSlot.model_validate_json(
            native_slot.model_dump_json(), context=slots.KnownSlotRoster(native_slot.players, (0,)))
    bad = native_slot.players[1].model_copy(update={"player_id": ""})
    broken = native_slot.model_copy(update={"players": (native_slot.players[0], bad, *native_slot.players[2:])})
    with pytest.raises(ValueError) as expected:
        slots._validated_slot(broken)
    with inspection_inputs(draw_plans=DrawPlans()):
        slots._validated_slot(native_slot)
        with pytest.raises(ValueError) as actual:
            slots._validated_slot(broken)
    assert type(actual.value) is type(expected.value)


@pytest.mark.pr_critical
def test_player_records_have_the_same_bytes_with_and_without_the_compiled_writer(native_slot, model_writer_scope):
    from beta_engine.domain.canonical_records import records_array_bytes, scoped_writer, written_records
    from beta_engine.experiment_gen2.ledger import u_text

    players = native_slot.players
    expected = u_text([item.model_dump(mode="json") for item in players]).encode()
    assert b"[" + b",".join(written_records(players)) + b"]" == expected == records_array_bytes(players)
    assert written_records(list(players)) is None and written_records((*players, object())) is None
    token = scoped_writer.set(None)
    try:
        assert written_records(players) is None
    finally:
        scoped_writer.reset(token)


@pytest.mark.pr_critical
def test_slot_assembly_uses_original_result_chunks_in_canonical_order(native_slot):
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.calendar_global_slots import calculate_match
    from beta_engine.experiment_gen2.ledger import u_text
    from beta_engine.experiment_gen2.slot_encoding import SlotEncoding, _object_parts

    owner = SimpleNamespace(run_id=native_slot.run_id, branch_id=native_slot.branch_id)
    evidence = SlotEncoding(owner, {})
    matches = tuple(
        calculate_match(native_slot, item, _observe_match=evidence.capture)
        for item in native_slot.remaining[:2]
    )
    for match in matches:
        raw = evidence.entries[id(match)].encoded
        parts = _object_parts(match, "result", (raw,))
        assert sum(part is raw for part in parts) == 1
        assert b"".join(parts).decode() == u_text(match.model_dump(mode="json"))

    for order in (matches, matches[::-1]):
        slot = native_slot.model_copy(update={
            "accepted": order, "inherited_match_ids": ('Žluťoučký "míček"\n🎾',)
        })
        assert evidence.compose(owner, slot) == u_text(slot.model_dump(mode="json"))
    matches[-1].result.rally_log.events[-1].event_hash = "a" * 64
    assert evidence.compose(owner, slot) is None


@pytest.mark.pr_critical
def test_serial_evidence_is_cleared_after_rejected_execution(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.runtime_l2 import L2Runtime
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _STEP_LOCK

    rt = object.__new__(L5Runtime)
    rt.reuse_result_bytes = True
    rt.store = SimpleNamespace(serial_encoding_stats={})
    rt._digests = {}
    rt._slot_encoding = None
    seen = []

    def competing_step():
        acquired = _STEP_LOCK.acquire(blocking=False)
        if acquired:
            _STEP_LOCK.release()
        return acquired

    def execute(self, request_json, *, journal):
        return self._apply_slot(SimpleNamespace(action="next-slot"), {}, SimpleNamespace(accepted=()))

    def reject(self, command, preview, slot, *, observe_match):
        encoding = self._slot_encoding
        assert observe_match.__self__ is encoding and encoding.owner is rt
        assert not threads.submit(competing_step).result(timeout=10)
        encoding.entries[1] = object()
        seen.append(encoding)
        raise ValueError("invalid result")

    monkeypatch.setattr(L2Runtime, "execute", execute)
    monkeypatch.setattr(L2Runtime, "_apply_slot", reject)
    with ThreadPoolExecutor(max_workers=1) as threads:
        for _ in range(2):
            with pytest.raises(ValueError, match="invalid result"):
                rt.execute({})
            assert rt._slot_encoding is None and not seen[-1].entries and seen[-1].owner is None
            assert threads.submit(competing_step).result(timeout=10)
    assert seen[0] is not seen[1]


@pytest.mark.pr_critical
def test_internal_serial_profile_has_an_explicit_rollback():
    import os

    script = (
        "import os; from beta_engine.experiment_gen2.internal import configure_internal_runtime; "
        "configure_internal_runtime(); print(os.environ.get('G2_SERIAL_RESULT_BYTES', '0'))"
    )
    env = {k: v for k, v in os.environ.items() if k != "SQUASH_GEN2_SERIAL_RESULT_BYTES"}
    for setting, expected in ((None, "1"), ("0", "0"), ("unexpected", "0")):
        if setting is not None:
            env["SQUASH_GEN2_SERIAL_RESULT_BYTES"] = setting
        assert subprocess.check_output([sys.executable, "-c", script], env=env, text=True).strip() == expected


PROBE_W58 = "calendar-2000-2001/probe-w58"


def _probe_document(tmp_path):
    """The shared W61 probe, moved to the first season of the prepared Run."""
    from beta_engine.domain.run_packages import CanonicalPackageDocument
    from tools.release_calendar_import_diagnostic import expected_input_bytes, source_document

    source = tmp_path / "calendar-input.json"
    source.write_bytes(expected_input_bytes())
    body = source_document(source).model_dump_json()
    return CanonicalPackageDocument.model_validate_json(
        body.replace('"2000/2001"', '"2030/2031"').replace("_year\":2000", "_year\":2030"))


def _apply_and_save(repo, document, *, command, selected=None, **choices):
    from uuid import uuid4

    from beta_engine.application.run_package_service import RunPackageService
    from beta_engine.application.run_working_draft_service import RunWorkingDraftService

    packages, scope = RunPackageService(repo), {"run_id": "run", "branch_id": "branch"}
    preview = packages.preview(**scope, document=document, **choices)
    applied = packages.confirm(
        **scope, document=document, command_id=command, selected_entities=selected,
        expected_head_revision_id=preview.saved_head_revision_id,
        expected_draft_version=preview.draft_version,
        expected_state_fingerprint=preview.current_state_fingerprint,
        expected_preview_fingerprint=preview.preview_fingerprint, **choices,
    )
    RunWorkingDraftService(repo, lambda *_: uuid4().hex).save(**scope, expected_draft_version=applied.draft_version)


def _plan_branches(source):
    plan = subprocess.run(invoke("plan-migration", source, "--run", "run"), check=True,
                          text=True, capture_output=True, timeout=120).stdout
    return {row["branch_id"]: row for row in json.loads(plan)["branches"]}


def _migrate(source, target, head):
    return subprocess.run(invoke("migrate", source, target, "--run", "run", "--branch", "branch",
                                 "--saved-head", head), text=True, capture_output=True, timeout=120)


def test_migration_accepts_a_saved_calendar_inside_the_run_clock(tmp_path, prepared_slots_w52):
    source, target = tmp_path / "source.sqlite", tmp_path / "gen2.sqlite"
    copy_database(prepared_slots_w52[0], source)
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        _apply_and_save(stock.app.state.runtime.repository, _probe_document(tmp_path), command="without-w58",
                        selected=("calendar-2000-2001/calendar.metadata", "calendar-2000-2001/probe-w10"))
        head = inspect(stock)["saved_head_revision_id"]
    row = _plan_branches(source)["branch"]
    assert "incompatible_calendar_events" not in row and row["selected_branch_migration_candidate"]
    migrated = _migrate(source, target, head)
    assert migrated.returncode == 0 and target.exists(), migrated.stderr


def test_migration_refuses_saved_calendar_event_until_its_date_is_reviewed(tmp_path, monkeypatch, prepared_slots_w52):
    """A W58 event Saved into W52 before #2295 must not travel into Gen II unnoticed."""
    from beta_engine.application import run_package_service
    from beta_engine.domain.calendar import calendar_import_compatibility
    from tests.api.test_native_fork_public_continuation import fork

    source, target = tmp_path / "source.sqlite", tmp_path / "gen2.sqlite"
    copy_database(prepared_slots_w52[0], source)
    document = _probe_document(tmp_path)
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        with monkeypatch.context() as before_fix:
            before_fix.setattr(calendar_import_compatibility, "validate_calendar_entity_for_run_calendar",
                               lambda entity, calendar: ())
            before_fix.setattr(run_package_service, "review_calendar_dates", lambda *_, **__: {})
            _apply_and_save(stock.app.state.runtime.repository, document, command="before-the-fix")
        view = inspect(stock)
        head = view["saved_head_revision_id"]
        assert view["saved"]
        created = fork(stock, head, name="Calendar fork")
        child = created["branch_id"]
        nested = fork(stock, created["saved_head_revision_id"], name="Nested fork", branch=child)["branch_id"]
    original = hashlib.sha256(source.read_bytes()).hexdigest()

    branches = _plan_branches(source)
    refused = _migrate(source, target, head)
    staged = subprocess.run(invoke(
        "stage-fork-inputs", source, target, "--run", "run", "--branch", child,
        "--saved-head", branches[child]["saved_head_revision_id"],
        "--source-content-hash", branches[child]["source_content_hash"],
    ), text=True, capture_output=True, timeout=120)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == original
    for owner in ("branch", child, nested):
        assert branches[owner]["incompatible_calendar_events"] == {PROBE_W58: [
            "duration_overflows_run_calendar", "end_season_week_out_of_range", "season_week_out_of_range",
            "start_season_week_out_of_range", "year_week_out_of_range"]}
        assert "incompatible_saved_calendar_events" in branches[owner]["blockers"]
        assert not branches[owner]["selected_branch_migration_candidate"]
    for result in (refused, staged):
        assert result.returncode and PROBE_W58 in result.stderr
    assert not target.exists()

    # The reviewed date repairs the ordinary Branch through a normal Save.
    # A frozen fork keeps its own source and stays blocked.
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        _apply_and_save(stock.app.state.runtime.repository, document, command="review-w58",
                        calendar_weeks={PROBE_W58: 51})
        head = inspect(stock)["saved_head_revision_id"]
    repaired = _plan_branches(source)
    assert "incompatible_calendar_events" not in repaired["branch"]
    assert repaired["branch"]["selected_branch_migration_candidate"]
    assert "incompatible_calendar_events" in repaired[child]
    migrated = _migrate(source, target, head)
    assert migrated.returncode == 0 and target.exists(), migrated.stderr
