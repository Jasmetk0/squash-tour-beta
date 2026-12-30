"""A Replay in segments executes and compares exactly what the Replay in one process does."""

import json
import multiprocessing
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import pytest

from beta_engine.experiment_gen2 import replay_segments


def test_boundaries_cover_every_step_once():
    for last in (0, 1, 2, 99, 100, 101, 1762):
        for size in (1, 7, 100):
            parts = replay_segments.boundaries(last, size=size)
            assert parts[0][0] == 0 and parts[-1][1] == last
            assert all(a[1] == b[0] for a, b in zip(parts, parts[1:]))
            assert all(end - start <= size for start, end in parts)


def _killed(*_):
    os._exit(9)


def _beat(path):
    for count in range(1200):
        Path(path).write_text(str(count))
        time.sleep(0.1)


def _parent(path):
    with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"), max_tasks_per_child=1,
                             initializer=replay_segments.end_with_parent) as pool:
        pool.submit(_beat, path).result()


def test_a_killed_replay_leaves_no_segment_behind(tmp_path):
    path = tmp_path / "beat"
    parent = multiprocessing.get_context("spawn").Process(target=_parent, args=(str(path),))
    parent.start()
    try:
        for _ in range(600):
            if path.exists():
                break
            time.sleep(0.1)
        assert path.exists()
    finally:
        parent.kill()
        parent.join()
    time.sleep(3)
    last = path.read_text()
    time.sleep(1)
    assert path.read_text() == last


def exercise(source, work):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import l5audit
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    path = work / "career.sqlite"
    shutil.copyfile(source, path)
    with closing(sqlite3.connect(path)) as conn:
        run = conn.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()[0]
        [(branch,)] = conn.execute("SELECT branch_id FROM l5_branches")

    def replay(path, workers, *, pointer=branch, **kwargs):
        done = []
        with closing(L5Store(path, run_id=run)) as store:
            result = l5audit.replay_audit(store, run, pointer, workers=workers,
                                          progress=lambda count, rid: done.append((count, rid)), **kwargs)
            return result, done, l5audit.lineage(store, run, pointer)

    # A Restore in the middle, then the career goes on: the segments around it
    # need earlier revisions and one of them ends or starts next to it.
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        chain = store.authenticated_lineage(run, branch)[::-1]
        rt.restore(chain[60][0], "restored")
        assert rt.tour_fingerprint == chain[60][2]["tour_fingerprint"]
        for index, (_, _, header) in enumerate(chain[61:90]):
            [digest] = header["steps"]
            command = store.get_json(digest)["command"]  # reviewed again: it names the Saved head
            bench._exec_and_save(rt, command["action"], command["command_id"], edition_id=command["edition_id"],
                                 data=command["data"], save_id=f"again-{index}", timers={})

    with patch.object(replay_segments, "reader_limit", return_value=2), \
            patch.object(replay_segments, "SEGMENT", 45):
        single, every, chain = replay(path, 1)
        split, ends, _ = replay(path, 2)
        assert split == single and split["revisions"] == len(chain) - 1
        assert [count for count, _ in every] == list(range(1, len(chain)))
        assert sorted(count for count, _ in ends) == [end for _, end in replay_segments.boundaries(len(chain) - 1, size=45)]
        assert replay(path, 2, until=60)[0] == replay(path, 1, until=60)[0]

        # Two wrong revisions in different segments. Rebind every later header, so
        # that only the execution itself can find them, and expect the first one.
        def forged(marks, *, restore_defect=None):
            damaged = work / "damaged.sqlite"
            shutil.copyfile(path, damaged)
            with closing(L5Store(damaged, run_id=run)) as store:
                parent = None
                for index, (rid, root) in enumerate(chain):
                    header = store.read_header(run, rid, root) if parent is None else json.loads(
                        store.db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (rid,)).fetchone()[0])
                    if index in marks:
                        if restore_defect == "self":
                            header["change_summary"]["target_saved_revision_id"] = rid
                        elif restore_defect == "null_steps":
                            header["steps"] = None
                        elif restore_defect == "wrong_parent":
                            header["change_summary"]["previous_head_revision_id"] = rid
                        else:
                            header["steps"] = []
                        parent = parent or root
                    if parent is not None:
                        if index > min(marks):
                            header["parent_root"] = parent
                        text = u_text(header)
                        parent = l5audit.hashlib.sha256(text.encode()).hexdigest()
                        store.db.execute("UPDATE l5_revisions SET header=?, root=? WHERE revision_id=?",
                                         (text.encode(), parent, rid))
                store.db.execute("UPDATE l5_branches SET head_root=? WHERE branch_id=?", (parent, branch))
            return damaged

        # A Fork continues the same chain under a pointer of its own.
        forked = work / "forked.sqlite"
        shutil.copyfile(path, forked)
        with closing(L5Store(forked, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
            rt.fork("fork", "fork-start")
        whole = replay(forked, 1, pointer="fork")[0]
        assert replay(forked, 2, pointer="fork")[0] == whole and whole["head"] == "fork-start"

        # An anchor only moves the base, the rest is split as usual.
        anchored = work / "anchored.sqlite"
        shutil.copyfile(path, anchored)
        with closing(L5Store(anchored, run_id=run)) as store:
            l5audit.write_anchor(store, run, branch, *chain[30], 1)
        resumed = replay(anchored, 1, from_anchor=True)[0]
        assert replay(anchored, 2, from_anchor=True)[0] == resumed and resumed["revisions"] == len(chain) - 31

        # Even when W52 history before the anchor is not executed again, the
        # Restore still needs its exact target (chain[60]) from that prefix.
        with closing(L5Store(anchored, run_id=run)) as store:
            l5audit.write_anchor(store, run, branch, *chain[61], 1)
        resumed = replay(anchored, 1, from_anchor=True)[0]
        assert resumed["started_at"] == chain[61][0] and resumed["head"] == single["head"]
        assert resumed["revisions"] == len(chain) - 62 and resumed["anchor"] == "ok"
        assert replay(anchored, 2, from_anchor=True)[0] == resumed

        # A Restore cannot serve as its own evidence, even with a consistent stored root.
        position = next(i for i, (rid, _) in enumerate(chain) if rid == "restored")
        for defect in ("self", "null_steps", "wrong_parent"):
            damaged = forged({position}, restore_defect=defect)
            with closing(L5Store(damaged, run_id=run)) as store:
                bad = l5audit.lineage(store, run, branch)
                with pytest.raises(G2IntegrityError, match="Restore restored does not reproduce"):
                    l5audit.replay_range(store, run, branch, branch, bad, position - 1, position)

        # A killed child is no verdict about the career.
        with patch.object(replay_segments, "_segment", _killed), pytest.raises(BrokenProcessPool):
            replay(path, 2)

        damaged = forged({20, 100})
        for workers in (1, 2):
            with pytest.raises(G2IntegrityError, match=chain[20][0]):
                replay(damaged, workers)
        # Damage only in the last segment is found although all others pass.
        damaged = forged({len(chain) - 3})
        with pytest.raises(G2IntegrityError, match=chain[-3][0]):
            replay(damaged, 2)
    changed_matches(path, run, branch, chain)
    return single


def changed_matches(path, run, branch, chain):
    """A match changed only while the results of its known Edition are read is refused at once."""
    from beta_engine.domain.tournaments import calendar_tour, inspection_inputs
    from beta_engine.experiment_gen2 import l5audit
    from beta_engine.experiment_gen2.l5store import L5Store

    def score(match):
        return match.result.sets_won, match.result.winner_player_id, lambda value: value + 1

    def kind(match):
        return match.result.stamina_log.transitions[0].__dict__, "elapsed_seconds", lambda value: Decimal(str(value))

    def replay(change):
        original, done, used = calendar_tour.edition_results, [], []

        def results(authority, event):
            memo = (inspection_inputs._current() or {}).get("terminal_digests")
            known = memo is not None and authority.tournament_fingerprint in {row[0] for row in memo._entries.values()}
            if used or not known:
                return original(authority, event)
            place, key, new = change(event.matches[0])
            hits, old = memo.hits, place[key]
            place[key] = new(old)
            try:
                return original(authority, event)
            finally:
                place[key] = old
                used.append(memo.hits - hits)

        with closing(L5Store(path, run_id=run)) as store, patch.object(calendar_tour, "edition_results", results):
            try:
                l5audit.replay_range(store, run, branch, branch, chain, 0, len(chain) - 1,
                                     progress=lambda count, _: done.append(count))
            except (ValueError, RuntimeError) as error:
                return used, len(done), str(error)
        return used, len(done), None

    for change in (score, kind):
        used, done, error = replay(change)
        assert used == [0] and 0 < done < len(chain) - 1, (change.__name__, used, done)
        assert "differs from its exact terminal source" in error


@pytest.mark.smoke
def test_replay_segments_of_a_real_career():
    subprocess.run([sys.executable, "-m", "tests.experiment_gen2.test_replay_segments"], check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if sys.argv[1:]:
            source = Path(sys.argv[1])
        else:
            from tools.make_gen2_recovery_depth import generate

            generate(work / "career", last=62)
            source = work / "career/62.sqlite"
        print(json.dumps(exercise(source, work)))
