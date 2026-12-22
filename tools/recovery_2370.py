"""Adversarial live fault, unsaved draft recovery and real ancestor Restore on disposable copies."""
import json
import shutil
import sys
import tempfile
from contextlib import closing, contextmanager
from pathlib import Path
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench
from tools import live_match_2370 as live
from tools.measure_live_2370 import instrument, slots


def verify(folder):
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    ids = json.loads((folder / "probe.meta.json").read_text())
    command, save = json.loads((folder / "command.json").read_text())
    metrics = {"serial": 0., "effects": 0., "prepare": 0., "n": 0}
    identity = {}

    @contextmanager
    def opened():
        with (closing(bench.L5Store(path, run_id=ids["run_id"])) as store,
              closing(bench.L5Runtime.open(store, **ids)) as rt):
            yield rt

    validate = live.validate
    count = 0

    def corrupt(request, reply):
        nonlocal count
        count += 1
        return validate(request, reply[:-1] if count == 2 else reply)

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "copy.sqlite"
        shutil.copyfile(folder / "dense.sqlite", path)
        with opened() as rt, live.Pool(2) as pool:
            prior = rt.head_id, rt.head_root
            target = rt.header["components"]
            try:
                with instrument(rt, pool, metrics, identity), patch.object(live, "validate", corrupt):
                    bench._exec_and_save(rt, "next-slot", command, save_id=save, timers={})
            except ValueError as exc:
                assert str(exc) == "Mismatched live result"
            else:
                raise RuntimeError("Corruption accepted")
            assert count == 2 and metrics["n"] == 1 and not pool.children
            assert rt._slot_encoding is None and not rt.pending
            assert tuple(rt.store.branch_head(rt.run_id, rt.pointer_id)) == prior
            assert rt.store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)

        with opened() as rt, live.Pool(2) as pool:
            assert not rt.recovery and (rt.head_id, rt.head_root) == prior
            with instrument(rt, pool, metrics, identity):
                result = bench._exec_and_save(rt, "next-slot", command, timers={})
            assert pool.matches == 32
            draft = rt.cp_fp, rt.tour_fingerprint
        with (patch.object(live.Pool, "__enter__", side_effect=AssertionError("replay pool")),
              patch.object(slots, "_simulate_slot_match", wraps=slots._simulate_slot_match) as serial,
              opened() as rt):
            assert rt.recovery["status"] == "recovered" and serial.call_count == 32
            assert (rt.cp_fp, rt.tour_fingerprint) == draft
            assert rt.receipt_ids.get(command).result == result
            rt.save(save)
            saved = rt.head_id, rt.head_root
            audit_checkpoint(rt.store, rt.run_id, *saved)
        with opened() as rt:
            assert (rt.head_id, rt.head_root) == saved
            rt.restore(prior[0], "restore-2370", previous_viewer_branch_id=rt.branch_id,
                       restored_viewer_branch_id=rt.branch_id)
            assert rt.header["components"] == target
            restored = rt.head_id, rt.head_root
        with opened() as rt:
            assert (rt.head_id, rt.head_root) == restored
            assert rt.header["components"] == target and saved in rt.ancestors()
            audit_checkpoint(rt.store, rt.run_id, *restored)
    print("Fault rollback, 32 live, 32 serial replay, Save, audit, ancestor Restore and cold reopen passed")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
