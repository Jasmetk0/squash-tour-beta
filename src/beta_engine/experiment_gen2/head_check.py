"""Opt-in: verify the past seasons of an opened career in a child process, before the first Save.

Opening a career verifies every archived Edition, Draw and Finals again. That
grows by many seconds with each past season, and nobody can use the career
meanwhile. With ``SQUASH_GEN2_VERIFIED_HEADS=background`` the Admin

* authenticates the lineage and strictly decodes, validates and fingerprints the
  open window itself, exactly as before,
* lets one read-only child open the same Saved head with the complete
  verification, and shows and plays the career in its Working Draft meanwhile,
* creates no Saved revision, Restore or Fork before this head has passed. The
  first of them waits for the child, and the store itself refuses to write one.

A missing or negative answer of the child is no verdict. This process then
verifies the head completely itself and reports real damage as it always did.
From then on the runtime refuses every further command and page.

This CHANGES one guarantee: damage in a past season is reported after the career
was opened, no longer instead of opening it. Nothing is stored, the next start
verifies everything again. A Replay and every other reader verify at once.
"""

import logging
import multiprocessing
import os
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing, suppress

from beta_engine.experiment_gen2.inspection_budget import (
    end_readers,
    end_with_parent,
    held_mib,
    other_helpers,
    reader_limit,
    register_helper,
)
from beta_engine.experiment_gen2.ledger import G2IntegrityError

CHILD_MIB = 3072  # the child and its own readers
PARENT_MIB = 1536  # what the playing process may still grow meanwhile
TREE_MIB = 8192


def _room():
    held = None if other_helpers() else held_mib()
    return (held is not None and held + PARENT_MIB + CHILD_MIB <= TREE_MIB
            and reader_limit(worker_mib=CHILD_MIB, reserve_mib=PARENT_MIB) >= 2)


def _start():
    """In the child: everything the player waits for goes first."""
    end_with_parent()
    if hasattr(os, "nice"):
        os.nice(10)
    else:
        import ctypes

        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = ctypes.c_void_p
        kernel.SetPriorityClass(ctypes.c_void_p(kernel.GetCurrentProcess()), 0x4000)  # below normal


def _verified(path, identity, run_id, sporting, pointer, head):
    """In the child: what a complete load of this exact head has read, or None."""
    os.environ["SQUASH_GEN2_VERIFIED_HEADS"] = "process"
    try:
        from beta_engine.experiment_gen2.internal import configure_internal_runtime

        configure_internal_runtime()
        from beta_engine.experiment_gen2 import verified_heads
        from beta_engine.experiment_gen2.l5store import L5Store
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

        with closing(L5Store.inspection_reader(path, run_id, identity)) as store:
            with closing(L5Runtime.open(store, run_id, sporting, pointer=pointer, recover=False)) as runtime:
                store.assert_same_file()
                return (runtime.head_id, runtime.head_root) == head and verified_heads.exported(runtime)
    except Exception:  # the playing process repeats the verification and reports its failure
        return None


class HeadCheck:
    """The verification of one loaded head. ``status`` is running, passed or failed."""

    def __init__(self, rt):
        self.head = rt.head_id, rt.head_root
        self.status, self.failure = "running", None
        self._pool = ProcessPoolExecutor(
            max_workers=1, mp_context=multiprocessing.get_context("spawn"), initializer=_start)
        try:
            self._future = self._pool.submit(
                _verified, str(rt.store.path), rt.store.file_identity, rt.run_id, rt.branch_id, rt.pointer_id, self.head)
            for child in tuple(self._pool._processes.values()):
                register_helper(child, CHILD_MIB)
        except BaseException:
            self.stop()
            raise

    def settle(self, rt, *, wait):
        """Take the answer if there is one, or wait for it. Raises if the head did not pass."""
        if self.status == "running" and (wait or self._future.done()):
            self._finish(rt)
        if self.failure is not None:
            raise G2IntegrityError("A past season of this career did not pass its verification") from self.failure

    def require_passed(self):
        """The last guard before any new revision."""
        if self.status != "passed":
            raise G2IntegrityError("No Saved revision before the past seasons of this career are verified")

    def _finish(self, rt):
        from beta_engine.experiment_gen2 import verified_heads

        answer = None
        try:
            answer = self._future.result()
        except Exception as failure:
            logging.getLogger(__name__).warning("Gen II head check ended early: %s", type(failure).__name__)
        finally:
            self.stop()
        try:
            if not (answer and verified_heads.imported(rt, self.head, answer)):
                self._repeat(rt)
        except Exception as failure:
            self.status, self.failure = "failed", failure
        else:
            self.status = "passed"

    def _repeat(self, rt):
        """The complete verification in this process, on a disposable reader of the same Saved head."""
        from beta_engine.experiment_gen2.runtime_l5 import historical_reader

        with historical_reader(rt, rt.branch_id, rt.pointer_id, self.head, semantic=True):
            pass

    def stop(self):
        pool, self._pool = self._pool, None
        if pool is not None:
            end_readers(pool)
            with suppress(RuntimeError):
                pool.shutdown(wait=True, cancel_futures=True)


def start(rt):
    """A started check of the head that this runtime is just loading, or None: then verify now."""
    if not _room():
        return None
    try:
        return HeadCheck(rt)
    except Exception as failure:
        logging.getLogger(__name__).warning("Gen II head check not started: %s", type(failure).__name__)
        return None


