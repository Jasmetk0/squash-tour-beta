"""A Replay in segments executes and compares exactly what the Replay in one process does."""

import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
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

    def replay(path, workers, **kwargs):
        done = []
        with closing(L5Store(path, run_id=run)) as store:
            result = l5audit.replay_audit(store, run, branch, workers=workers,
                                          progress=lambda count, rid: done.append((count, rid)), **kwargs)
            return result, done, l5audit.lineage(store, run, branch)

    # A Restore in the middle: the segments around it need earlier revisions.
    with closing(L5Store(path, run_id=run)) as store, closing(L5Runtime.open(store, run, branch)) as rt:
        chain = l5audit.lineage(store, run, branch)
        rt.restore(chain[-9][0], "restored")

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
        def forged(marks):
            damaged = work / "damaged.sqlite"
            shutil.copyfile(path, damaged)
            with closing(L5Store(damaged, run_id=run)) as store:
                parent = None
                for index, (rid, root) in enumerate(chain):
                    header = store.read_header(run, rid, root) if parent is None else json.loads(
                        store.db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (rid,)).fetchone()[0])
                    if index in marks:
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

        damaged = forged({20, 100})
        for workers in (1, 2):
            with pytest.raises(G2IntegrityError, match=chain[20][0]):
                replay(damaged, workers)
        # Damage only in the last segment is found although all others pass.
        damaged = forged({len(chain) - 3})
        with pytest.raises(G2IntegrityError, match=chain[-3][0]):
            replay(damaged, 2)
    return single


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
