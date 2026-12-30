"""Automatic Recovery readers on real Saved slots, in an isolated interpreter."""

from concurrent.futures.process import BrokenProcessPool
from contextlib import closing, contextmanager
import multiprocessing
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
from unittest.mock import patch

import pytest


@contextmanager
def capacity(cpus=2, free_mib=4608):
    """Supply machine readings, leaving the decision and the processes real."""
    from beta_engine.experiment_gen2 import inspection_budget

    with (
        patch.dict(os.environ),
        patch.object(inspection_budget, "_cpu_budget", lambda: cpus),
        patch.object(inspection_budget, "_available", lambda: free_mib * 2**20),
        patch.object(inspection_budget, "resident_mib", lambda: 256),
    ):
        os.environ.pop("SQUASH_GEN2_MAX_READERS", None)
        yield


@contextmanager
def _opened(path):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with closing(sqlite3.connect(path)) as db:
        run, = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        (branch,), = db.execute("SELECT branch_id FROM l5_branches")
    # Open cold each time. Do not warm the store's archive facts during setup.
    with (
        patch.dict(
            os.environ, SQUASH_GEN2_ARCHIVE_FACTS="0", SQUASH_GEN2_ARCHIVE_READERS="0",
            SQUASH_GEN2_VERIFIED_HEADS="0", SQUASH_GEN2_FINALS_DIRECT_EVENTS="0",
        ),
        closing(L5Store(path, run_id=run)) as store,
        closing(L5Runtime.open(store, run, branch)) as rt,
    ):
        yield rt


def _lose_worker(readers):
    from beta_engine.experiment_gen2 import load_readers

    digest, future = next(iter(readers.futures.items()))
    child, = readers.pool._processes.values()
    child.kill()
    with pytest.raises(BrokenProcessPool):
        future.result(load_readers.STALL_SECONDS)
    return digest


def _worker_final(readers, store, mid):
    from beta_engine.experiment_gen2 import load_readers
    from beta_engine.experiment_gen2.l5store import packed_digest

    for digest, future in readers.futures.items():
        ids, packed = future.result(load_readers.STALL_SECONDS)
        if mid in ids:
            assert ids == (mid,)
            assert packed == packed_digest(store._read_blob_body(digest))
            return digest
    pytest.fail("No child validated the final")


def _read(rt, expected, children, *, kill=False):
    from beta_engine.experiment_gen2 import load_readers

    grants, original = [], load_readers._children

    def decide():
        grants.append(original())
        return grants[-1]

    with (
        patch.dict(os.environ, SQUASH_GEN2_ARCHIVE_FACTS="1", SQUASH_GEN2_ARCHIVE_READERS="load"),
        patch.object(load_readers, "_children", decide),
        load_readers.load_readers(rt, lambda: rt.native_qmain.all_finals[0].direct_entry_event_ids),
    ):
        assert grants == [children]
        readers = rt.store.load_readers
        assert (readers is not None) == bool(children)
        if readers is not None:
            # Only automatic readers can be attached to a store. A helper
            # constructed by _check_archive_children cannot satisfy this check.
            digest = _lose_worker(readers) if kill else _worker_final(readers, rt.store, expected.match_id)
        actual, = rt.grouped_match_details([expected.match_id], named_only=True)
        assert actual == expected
        if readers is not None:
            assert digest not in readers.futures
            assert (readers.pool is None) == kill
    assert rt.store.load_readers is None and not multiprocessing.active_children()


def _close_early(rt, mid):
    """Closing the group iterator must reap even a process stuck before startup."""
    from beta_engine.experiment_gen2 import history_lookup
    from beta_engine.experiment_gen2.runtime_l5 import _event_model

    segment = rt._segment_element("cp.events", "match:" + mid)
    groups = {(segment["start"], tuple(segment["elements"])): {mid}}
    with (
        patch.dict(os.environ, SQUASH_GEN2_ARCHIVE_READERS="1"),
        capacity(free_mib=8192),
        closing(history_lookup._group_texts(rt, groups, _event_model, None)) as stream,
    ):
        next(stream)
        assert multiprocessing.active_children()
    assert not multiprocessing.active_children()


@contextmanager
def _guard_stuck_workers():
    # A stalled spawn never enters end_with_parent. Reap only this isolated
    # interpreter's children if the cleanup under test itself stops responding.
    from beta_engine.experiment_gen2.inspection_budget import STALL_SECONDS

    def abort():
        try:
            for child in multiprocessing.active_children():
                child.kill()
        finally:
            os._exit(124)

    timer = threading.Timer(STALL_SECONDS, abort)
    timer.start()
    try:
        yield
    finally:
        timer.cancel()
        timer.join()


def _scenario(work):
    from tools.make_gen2_recovery_depth import generate

    generate(work / "career", last=10)
    path = work / "career/10.sqlite"

    from beta_engine.experiment_gen2 import archive_workers, inspection_budget
    from tests.experiment_gen2.stuck_helpers import new_processes_never_start

    # As in test_recovery_career: this small generated archive has nine events.
    with patch.object(archive_workers, "MIN_EVENTS", 1):
        with _opened(path) as rt:
            edition, = rt.native_qmain.all_finals[0].direct_entry_event_ids
            expected = rt.match_detail(edition + ":main:R2-N1")
        for cpus, free_mib, children in ((1, 8192, 0), (2, 4607, 0), (2, 4608, 1)):
            with _opened(path) as rt, capacity(cpus, free_mib):
                _read(rt, expected, children)
        with _opened(path) as rt, capacity(), _guard_stuck_workers(), new_processes_never_start(work / "career"):
            _read(rt, expected, 1, kill=True)
            _close_early(rt, expected.match_id)
        assert not inspection_budget._stalled


def test_recovery_reader_capacity_loss_and_early_close(tmp_path):
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_s_recovery", str(tmp_path)], check=True)


if __name__ == "__main__":
    _scenario(Path(sys.argv[1]))
