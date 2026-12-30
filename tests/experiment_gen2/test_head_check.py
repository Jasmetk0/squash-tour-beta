"""An opened career may be used before its past seasons are verified, but nothing is Saved before that."""

import asyncio
import multiprocessing
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2 import head_check, inspection_budget, verified_heads
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


def _runtime(**answers):
    class Pool:
        def submit(self, *args):
            return SimpleNamespace(done=lambda: answers["done"], result=lambda: answers["result"]())

        _processes = {}

        def shutdown(self, **_):
            pass

    rt = SimpleNamespace(head_id="r", head_root="root", run_id="run", branch_id="b", pointer_id="b",
                         store=SimpleNamespace(path="p", file_identity=(1, 2)))
    with patch.object(head_check, "ProcessPoolExecutor", lambda **_: Pool()):
        return rt, head_check.HeadCheck(rt)


def _lost():
    raise RuntimeError("the child is gone")


def test_nothing_is_written_before_the_answer():
    rt, check = _runtime(done=False, result=None)
    check.settle(rt, wait=False)
    assert check.status == "running"
    with pytest.raises(G2IntegrityError, match="before the past seasons"):
        check.require_passed()


@pytest.mark.parametrize("result", (lambda: None, lambda: False, _lost))
@pytest.mark.parametrize("sound", (True, False))
def test_without_a_proof_this_process_decides(result, sound):
    rt, check = _runtime(done=True, result=result)
    repeated = []

    def repeat(_, runtime):
        repeated.append(runtime)
        if not sound:
            raise G2IntegrityError("damaged")

    with patch.object(head_check.HeadCheck, "_repeat", repeat):
        if sound:
            check.settle(rt, wait=False)
            check.require_passed()
        for _ in range(0 if sound else 2):  # the verdict stays
            with pytest.raises(G2IntegrityError, match="did not pass"):
                check.settle(rt, wait=True)
            with pytest.raises(G2IntegrityError):
                check.require_passed()
    assert repeated == [rt] and check.status == ("passed" if sound else "failed")


def test_a_stuck_child_is_given_up():
    rt, check = _runtime(done=False, result=None)
    assert not check.answered()
    check._asked = -1e9
    assert not check.answered()  # nobody asked for long, or the computer slept
    check._idle = 1e9
    check._beat.value = 7
    assert not check.answered() and not check._idle  # it works
    check._idle = 1e9
    with patch.object(head_check, "helpers_stalled") as stalled, \
            patch.object(head_check.HeadCheck, "_repeat", lambda *_: None):
        check.settle(rt, wait=True)
    assert stalled.called and check.status == "passed"


@pytest.mark.parametrize("failure", (G2ConflictError("moved"), sqlite3.OperationalError("locked"), MemoryError()))
def test_another_writer_is_no_damage(failure):
    rt, check = _runtime(done=True, result=lambda: None)
    with patch.object(head_check.HeadCheck, "_repeat", side_effect=failure):
        with pytest.raises(G2ConflictError, match="try again"):
            check.settle(rt, wait=True)
        with pytest.raises(G2IntegrityError, match="before the past seasons"):
            check.require_passed()
    with patch.object(head_check.HeadCheck, "_repeat", lambda *_: None):
        check.settle(rt, wait=True)
    assert check.status == "passed"


def test_a_proof_of_another_scope_is_no_proof():
    rt = SimpleNamespace(run_id="run")
    verified_heads._PROCESS.clear()
    assert not verified_heads.imported(rt, ("r", "root"), ("other:complete:read", frozenset(), {}))
    assert not verified_heads._PROCESS


async def through_admin(path, run, branch):
    from beta_engine.api.gen2_admin import TourSaveRequest, create_gen2_admin_app
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit

    app = create_gen2_admin_app(path, run, branch)
    routes = {(r.path.rsplit("/", 1)[1], m): r.endpoint for r in app.routes for m in getattr(r, "methods", ())}
    request = SimpleNamespace(headers={})
    async with app.router.lifespan_context(app):
        rt = app.state.gen2
        assert rt.head_check.status == "running"
        command = CalendarTourCommand(
            action="transition", command_id="next-week", seed=231, expected_saved_head=rt.head_id,
            expected_checkpoint_fingerprint=rt.cp_fp, expected_tour_fingerprint=rt.tour_fingerprint,
            operator_label="FAX v0.3 Benchmark", audit_reason="FAX v0.3 native benchmark: transition")
        preview = await routes["preview", "POST"](request, command)
        await routes["execute", "POST"](request, CalendarTourCommit(
            command=command, explicit_confirmation=True,
            expected_preview_fingerprint=preview["preview_fingerprint"]), include_inspection=False)
        with patch.object(head_check.HeadCheck, "answered", lambda _: False):
            saving = asyncio.create_task(routes["save", "POST"](request, TourSaveRequest(
                expected_draft_version=rt.draft_version, expected_calendar_tour_fingerprint=rt.tour_fingerprint)))
            await asyncio.sleep(0.3)
            assert not saving.done() and rt.pending
            await routes["calendar-tour", "GET"]()
        saved = await saving
        assert saved["saved_revision"]["revision_id"] == rt.head_id and rt.head_check.status == "passed"
        return rt.tour_fingerprint, rt.cp_fp


def exercise(source, work):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import native_qmain, saved_reader
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(sqlite3.connect(source)) as conn:
        run = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch,)] = conn.execute("SELECT branch_id FROM l5_branches")
    calls, original = [], native_qmain.verify_live_sources

    def counted(rt, pilot, chain):
        calls.append(rt.head_id)
        return original(rt, pilot, chain)

    @contextmanager
    def opened(path, *, background=True):
        verified_heads._PROCESS.clear()
        verified_heads._PACKED.clear()
        calls.clear()
        with closing(L5Store(path, run_id=run)) as store, \
                closing(L5Runtime.open(store, run, branch, background=background)) as rt:
            yield rt

    def copy(name):
        return shutil.copyfile(source, work / name)

    def play(rt):
        bench._exec_and_save(rt, "transition", "next-week", save_id="played", timers={})
        return rt.head_root, rt.tour_fingerprint, rt.cp_fp

    def revisions(path):
        with closing(sqlite3.connect(path)) as conn:
            return conn.execute("SELECT revision_id FROM l5_revisions ORDER BY revision_id").fetchall()

    def child_of(rt):
        [child] = rt.head_check._pool._processes.values()
        return child

    def vouches(rt):
        with patch.dict(os.environ, {saved_reader.FLAG: "1"}):
            return saved_reader.vouch(rt, rt.store.db.execute("PRAGMA data_version").fetchone()[0])

    with patch.object(native_qmain, "verify_live_sources", counted):
        with patch.dict(os.environ, {verified_heads.FLAG: "off"}), opened(copy("off.sqlite")) as rt:
            assert rt.head_check is None and len(calls) == 1
            expected = play(rt)
        with patch.dict(os.environ, {verified_heads.FLAG: "background"}):
            # Every other reader, and a computer without room for a child, verifies at once.
            path = copy("plain.sqlite")
            with opened(path, background=False) as rt:
                assert rt.head_check is None and len(calls) == 1
            with patch.object(head_check, "_room", lambda: False), opened(path) as rt:
                assert rt.head_check is None and len(calls) == 1

            with patch.object(head_check, "_room", lambda: True):
                # The child proves the head. The same career follows, also for a Restore and a Fork.
                with opened(path) as rt:
                    saved = rt.head_id
                    assert not calls and rt.head_check.status == "running"
                    with pytest.raises(G2IntegrityError, match="before the past seasons"):
                        rt.store.put_revision({})
                    assert not vouches(rt)
                    assert play(rt) == expected and rt.head_check.status == "passed" and not calls
                    assert vouches(rt)
                    rt.restore(saved, "restored")
                    assert not calls
                    rt.fork("sibling", "fork-head")
                with opened(path) as rt:
                    rt.restore("played", "again")  # waits for the check of the open head
                    assert calls == ["played"] and rt.head_check is None and rt.store.write_guard is None

                # The Admin answers other requests while a Save waits, then saves the same revision.
                verified_heads._PROCESS.clear()
                assert asyncio.run(through_admin(copy("admin.sqlite"), run, branch)) == expected[1:]

                # A lost child: this process verifies the Saved head beside the unsaved step.
                with opened(copy("lost.sqlite")) as rt:
                    child_of(rt).kill()
                    assert play(rt) == expected and calls == [saved]

                # Closing the career ends the child.
                with opened(copy("closed.sqlite")) as rt:
                    child = child_of(rt)
                    assert child in multiprocessing.active_children() and inspection_budget.reader_limit(worker_mib=1) == 1
                assert not child.is_alive() and inspection_budget.reader_limit(worker_mib=1) > 1
                with pytest.raises(G2IntegrityError, match="before the past seasons"):
                    rt.store.write_guard()  # also after the career was closed

                # So does a career that does not open.
                with patch.object(L5Runtime, "_recover_draft", side_effect=RuntimeError("no draft")), \
                        patch.object(head_check.HeadCheck, "stop", autospec=True,
                                     side_effect=head_check.HeadCheck.stop) as stopped, \
                        pytest.raises(RuntimeError, match="no draft"), opened(copy("fails.sqlite")):
                    pass
                assert stopped.called

                # An unsaved step is repeated beside the check, also if that needs a second attempt.
                path = copy("draft.sqlite")
                with opened(path, background=False) as rt, patch.object(L5Runtime, "save"):
                    play(rt)
                repeat, failed = L5Runtime.execute, []

                def once(rt, *args, **options):
                    if not failed:
                        failed.append(rt)
                        raise ValueError("first attempt")
                    return repeat(rt, *args, **options)

                with patch.object(L5Runtime, "execute", once), opened(path) as rt:
                    first = rt.head_check
                    assert rt.recovery["status"] == "rejected" and not calls
                    rt.recovery = rt._recover_draft()
                    assert rt.pending and rt.head_check is first
                    rt.save("played")
                    assert (rt.head_root, rt.tour_fingerprint, rt.cp_fp) == expected

                # Damage in the past: no Save, and no further command or page either.
                path = copy("damage.sqlite")
                with opened(path, background=False) as rt:
                    receipt = rt.closed["tour.receipts"].element_digests(rt.sink)[-1]
                with closing(sqlite3.connect(path)) as conn, conn:
                    conn.execute("UPDATE l5_blobs SET body=zeroblob(9) WHERE digest=?", (receipt,))
                before = revisions(path)
                with pytest.raises(G2IntegrityError), opened(path, background=False):
                    pass
                with opened(path) as rt:
                    with pytest.raises(G2IntegrityError, match="did not pass"):
                        play(rt)
                    assert calls == [saved] and rt.pending
                    for refused in (lambda: rt.preview(None), lambda: rt.execute({}), lambda: rt.save("s"),
                                    lambda: rt.inspection_scope().__enter__()):
                        with pytest.raises(G2IntegrityError, match="did not pass"):
                            refused()
                    assert not vouches(rt)
                assert revisions(path) == before


@pytest.mark.smoke
def test_a_real_career_opens_before_its_past_is_verified():
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_head_check"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if sys.argv[1:]:
            source = Path(sys.argv[1])
        else:
            from tools.make_gen2_recovery_depth import generate

            generate(work / "career", last=62)
            source = work / "career/62.sqlite"
        exercise(source, work)
