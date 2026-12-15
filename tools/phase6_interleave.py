"""Adversarial read on the exact Phase 6 runtime. No edit to the shipped engine."""
import asyncio
from contextlib import closing
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from beta_engine.experiment_gen2.internal import configure_internal_runtime

configure_internal_runtime()

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.experiment_gen2 import active_read as reads
from beta_engine.experiment_gen2.edition_inspection import EditionInspection
from beta_engine.experiment_gen2.ledger import G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import inspect, command
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer


def execute(rt):
    cmd = CalendarTourCommand.model_validate(command(rt.tour_view(), "next-slot", name="first"))
    preview = rt.preview(cmd)[0]
    result = rt.execute(dict(command=cmd.model_dump(mode="json"),
                             expected_preview_fingerprint=preview["preview_fingerprint"],
                             explicit_confirmation=True))
    assert result["impact"]["selected_match_ids"] and len(rt.pending) == 1


async def race(session, reader, rt, change, work):
    # Hold the last await in a real read. Mutate the real store via the normal
    # reducer on the owner thread. The stale task must fail BEFORE rendering.
    entered, leave = asyncio.Event(), asyncio.Event()
    token = reads._snapshot(rt, session.version)
    original = reads._preload

    async def hold(*args):
        await original(*args)
        entered.set()
        await leave.wait()

    def forbidden(*args):
        raise AssertionError("A stale read reached the renderer")

    with patch.object(reads, "_preload", hold):
        task = asyncio.create_task(session.full(rt, reader, token, forbidden))
        await asyncio.wait_for(entered.wait(), 5)
        try:
            work()
        finally:
            leave.set()
        try:
            await task
        except G2ConflictError as exc:
            assert "Stale Admin snapshot" in str(exc)
        else:
            raise AssertionError("Unexpected stale read")
    assert token != reads._snapshot(rt, session.version) and not session.lock.locked()
    print("READ_CONFLICT", change, "rejected before publishing", flush=True)


async def interleave(db, baseline):
    with closing(L5Store(db, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            original = rt.head_id
            initial = rt.cp_fp, rt.tour_fingerprint
            assert original == baseline
            session, reader = reads.ActiveRead(rt), EditionInspection()
            await race(session, reader, rt, "Execute", lambda: execute(rt))
            await race(session, reader, rt, "Save", lambda: rt.save("after-slot"))
            assert not rt.pending and rt.head_id == "after-slot"
            rt.fork("alternate", "fork-saved")
            changed = rt.cp_fp, rt.tour_fingerprint
            assert changed != initial
            await race(session, reader, rt, "Restore", lambda: rt.restore(original, "restored"))
            assert (rt.cp_fp, rt.tour_fingerprint) == initial
            assert [r[0] for r in rt.ancestors()[:3]] == ["restored", "after-slot", original]
            token = reads._snapshot(rt, session.version)
            with closing(L5Runtime.open(store, "run", "branch", pointer="alternate")) as fork:
                assert (fork.cp_fp, fork.tour_fingerprint) == changed
                try:
                    reads._require_same(fork, session.version, token)
                except G2ConflictError:
                    pass
                else:
                    raise AssertionError("A sibling Branch reused the viewer's token")
                assert reads._identity(fork, reads._snapshot(fork, session.version))["branch_id"] == "alternate"
            print("FORK", "pinned and isolated", flush=True)
            return initial


def exercise(root):
    source, db = root / "input.db", root / "private.db"
    with ApiServer(database_url=f"sqlite:///{source}") as admin:
        ready(admin)
        view = inspect(admin)
        head = view["saved_head_revision_id"]
        call("GET", admin.base_url + TOUR + "/v2/active", 404)
    subprocess.run(invoke("migrate", source, db, "--run", "run", "--branch", "branch", "--saved-head", head),
                   check=True, timeout=120)
    initial = asyncio.run(interleave(db, head))
    with serve(db, "--run", "run", "--branch", "branch") as (base, _):
        restored = call("GET", base + TOUR + "/v2/active", 200)
        assert restored["saved_head_revision_id"] == "restored" and restored["data"]["saved"]
        assert restored["checkpoint_fingerprint"] == view["checkpoint_fingerprint"]
        # Production CP hashes survive migration. The L5 Tour fingerprint
        # binds its segmented manifest and must equal the pre-mutation L5 value.
        assert (restored["checkpoint_fingerprint"], restored["tour_fingerprint"]) == initial
        assert restored["data"]["players"] == view["players"]
        assert restored["data"]["next_slot"] == view["next_slot"]
        assert restored["data"]["week"] == view["state"]["week"]
        call("GET", base + TOUR.replace("/branch/", "/alternate/") + "/v2/active", 404)
        call("GET", base + TOUR.replace("/admin/", "/viewer/") + "/v2/active", 404)
        print("RESTORED", "reopened, original state, new revision, scope intact", flush=True)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Assertions required")
    with tempfile.TemporaryDirectory() as work:
        exercise(Path(work))
