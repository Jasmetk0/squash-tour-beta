"""The complete anchor-free Replay of one chain, split into segments that run at the same time.

A Replay proves for every revision ``i`` that executing its stored steps on state
``i - 1`` gives exactly the stored state ``i`` (``replay_check`` compares every
component, the closed history, the steps and the fingerprints by digest). In one
process state ``i - 1`` is still in memory. It was just proven equal to the
stored one, so a segment may as well load it from the store:

* The first segment starts at the replayed base, exactly like the whole Replay.
* Every later segment starts at the revision where the segment before it ends.
  That one proves this stored state, this one proves everything after it.
* All segments must succeed. Then the base is proven, each stored state follows
  from the one before, and by induction the head is proven. If any segment
  fails, nothing is proven and the earliest failure is raised.
* A Restore compares with an earlier revision of the chain, which some segment
  proves. The final K-27 audit of the stored prefix runs once, in the last one.

So each step is executed once and each revision compared once, as before. What a
later segment does in addition is one more strict load of the stored state.
That load can also refuse a damaged stored state which nothing compares in one
process, so this Replay is at most stricter.

``workers`` is an upper limit. ``inspection_budget.reader_limit`` lowers it to
what the CPUs and the free memory allow, and ``TREE_MIB`` keeps the whole
process tree under the same limit as the Replay in one process.
"""

import multiprocessing
import os
import threading
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing

from beta_engine.experiment_gen2.inspection_budget import reader_limit
from beta_engine.experiment_gen2.l5store import L5Store

# Short enough for an even load, long enough to pay for the load of its start.
SEGMENT = 100
WORKER_MIB = 2560
TREE_MIB = 8192  # the limit of the whole process tree; the parent only waits


def boundaries(last, *, size):
    """Consecutive ``(first, last)`` index pairs which together cover every step once."""
    count = max(1, -(-last // size))
    marks = [last * i // count for i in range(count + 1)]
    return list(zip(marks, marks[1:]))


def _end_with_parent():
    """A killed Replay leaves no segment behind that still uses a CPU and gigabytes of memory."""
    def wait_for_parent():
        multiprocessing.parent_process().join()
        os._exit(1)  # nobody reads the result of this process any more

    threading.Thread(target=wait_for_parent, daemon=True).start()


def _segment(source, sporting, pointer, chain, first, last):
    from beta_engine.experiment_gen2.l5audit import replay_range

    path, run_id, identity = source
    with closing(L5Store.inspection_reader(path, run_id, identity)) as store:
        steps = replay_range(store, run_id, sporting, pointer, chain, first, last)
        store.assert_same_file()
    return steps


def replay_in_segments(store, run_id, sporting, pointer, chain, *, workers, progress=None):
    """The number of executed steps, after every segment has succeeded."""
    from beta_engine.experiment_gen2.l5audit import replay_range

    parts = boundaries(len(chain) - 1, size=SEGMENT)
    workers = min(workers, len(parts), TREE_MIB // WORKER_MIB, reader_limit(worker_mib=WORKER_MIB))
    if workers < 2:
        return replay_range(store, run_id, sporting, pointer, chain, 0, len(chain) - 1, progress=progress)
    source = (store.path, run_id, store.file_identity)
    steps, failures = 0, {}
    # A new process per segment returns the fragmented heap of the last one.
    pool = ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1, initializer=_end_with_parent,
                               mp_context=multiprocessing.get_context("spawn"))
    try:
        # Later weeks take longer. Starting with them leaves the short ones for the end.
        running = {pool.submit(_segment, source, sporting, pointer, chain, *part): part for part in reversed(parts)}
        while running:
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            for future in done:
                first, last = running.pop(future)
                failure = future.exception()
                if failure is None:
                    steps += future.result()
                    if progress:
                        progress(last, chain[last][0])
                    continue
                if isinstance(failure, BrokenProcessPool):
                    raise failure  # a killed process, for example out of memory, says nothing about the career
                failures[first] = failure
                # Only an earlier segment can still hold an earlier failure.
                for other, part in list(running.items()):
                    if part[0] > first and other.cancel():
                        del running[other]
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
    if failures:
        raise failures[min(failures)]
    store.assert_same_file()
    return steps
