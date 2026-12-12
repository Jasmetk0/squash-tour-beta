"""EXPERIMENT — DO NOT MERGE. Serial 2x2 L5 experiment, one fresh process per cell."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
FLAGS = {"G2_L5": "1", "G2_INCR": "1", "G2_SHARE": "1", "G2_K27": "1",
         "G2_PARALLEL": "4", "G2_PARALLEL_TRANSFER": "json", "PYTHONHASHSEED": "0"}
PLANS = {"short": (32, 2, 4, 2), "weeks": (1040, 16, 8, 3), "late": (1040, 16, 8, 1)}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def file_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def emit(kind, **values):
    print(json.dumps({"op": kind, **values}, separators=(",", ":")), flush=True)


def state(rt):
    return [rt.head_id, rt.head_root, rt.cp_fp, rt.tour_fingerprint]


def measure(args):
    from experiment_gen2_season import _Driver

    from beta_engine.experiment_gen2 import runtime_l5
    from beta_engine.experiment_gen2.parallel_slots import SlotWorkerInput

    population, editions, size, weeks = PLANS[args.plan]
    assert Path(runtime_l5.__file__).resolve().is_relative_to(ROOT)
    assert file_sha(args.db) == args.sha
    arm = args.arm
    assert all(os.environ[k] == v for k, v in FLAGS.items())
    emit("input", arm=arm, plan=args.plan, sha=args.sha, engine=args.pin, script=file_sha(Path(__file__)),
         flags={k: v for k, v in os.environ.items() if k.startswith("G2_")})
    proof = []

    class Driver(_Driver):
        def step(self, action, name, **kwargs):
            result = super().step(action, name, **kwargs)
            self.commands += 1
            if action == "next-slot":
                self.slot_seconds += result["execute"]
                event = self.rt.cp.events[-1]
                assert [m.match_id for m in event.accepted] == sorted(self.outputs)
                assert event.snapshot_fingerprint == self.snapshot
                assert len(event.authorities) == editions
                rows = [a.ranking_authority.ranking_snapshot.rows for a in event.authorities]
                if rows[0]:
                    assert len({id(r) for r in rows}) == (1 if self.rt.slot_ranking else editions)
            if action.endswith("transition"):
                self.transition_s += result["execute"]
            if action == "confirm-result":
                self.confirmed += 1
            proof.append(["step", action, name, self.rt.cp_fp, self.rt.tour_fingerprint])
            return result

        def save(self, rec):
            start = time.perf_counter()
            super().save(rec)
            self.save_seconds += time.perf_counter() - start
            self.saves += 1
            proof.append(["save", *state(self.rt)])

        def observe(self, slot, items, wire, chunks, texts):
            # Same projection and complete ordered match evidence in every arm.
            # Only the actual wire hashes and sizes are transport-specific.
            start = time.perf_counter()
            effective = SlotWorkerInput.from_slot(slot, items)
            projected = effective.model_dump_json()
            assert SlotWorkerInput.model_validate_json(projected) == effective
            assert effective.snapshot_fingerprint == slot.snapshot_fingerprint
            assert tuple(items) == slot.remaining and effective.players == slot.players
            if self.pool.compact_input:
                assert wire == projected
            elif args.plan == "short":
                assert type(slot).model_validate_json(wire) == slot
            order = [item.match_id for item in items]
            assert len(order) == len(set(order)) and set(order) == set(texts)
            self.outputs, self.snapshot = order, slot.snapshot_fingerprint
            proof.append(["slot", slot.number, self.snapshot, digest(projected), chunks,
                          [[mid, digest(texts[mid])] for mid in order]])
            self.wire.append([len(wire.encode()), digest(wire), len(chunks)])
            self.observation += time.perf_counter() - start

        def run_one(self, index):
            self.commands = self.saves = self.confirmed = 0
            self.save_seconds = self.slot_seconds = self.transition_s = self.observation = 0.0
            self.wire = []
            before = dict(self.pool.stats)
            wall, cpu = time.perf_counter(), time.process_time()
            if args.plan == "late":
                self.save(self.step("next-slot", "s1w6-slot-1"))
            else:
                if not self.play_week():
                    raise RuntimeError(self.out.getvalue()[-500:])
                assert self.confirmed == editions and self.transition_s > 0
                assert len(self.rt._saved_life) == len(self.rt._saved_health) == 1
            wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
            after = self.pool.stats
            assert not after["restarts"] and not after["parent_fallback"]
            assert after["matches"] - before["matches"] == (64 if args.plan == "late" else editions * (size - 1))
            assert len(self.wire) == (1 if args.plan == "late" else size.bit_length() - 1)
            assert len(self.rt.health.players) == population
            saved = state(self.rt)
            proof.append(["end", *saved])
            emit("part", index=index, wall=wall, cpu=cpu, saves=self.saves, save=self.save_seconds,
                 commands=self.commands, transition=self.transition_s, slots=self.slot_seconds,
                 observation=self.observation, wire=self.wire, proof=proof, pool=after,
                 hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            proof.clear()
            # Close the actual SQLite connection too. Continue with the same worker pool.
            started = time.perf_counter()
            self.rt.close()
            self.store.close()
            self.store = runtime_l5.L5Store(args.db)
            self.store.slot_pool = self.pool
            self.rt = self.runtime.open(self.store, "run", "branch", semantic=True)
            assert state(self.rt) == saved and self.rt.recovery is None
            assert self.store.revision_numbering() == self.counter
            emit("restart", state=saved, wall=time.perf_counter() - started)
            return wall, cpu

    started, cpu = time.perf_counter(), time.process_time()
    d = Driver(SimpleNamespace(store=args.db, editions=editions, size=size), io.StringIO())
    assert d.pool.compact_input == (arm in "CD") and d.rt.slot_ranking == (arm in "BD")
    assert d.rt.recovery is None
    d.pool.observer = d.observe
    emit("open", state=state(d.rt), wall=time.perf_counter() - started)
    parts = [d.run_one(i) for i in range(weeks)]
    d.pool.close()
    d.rt.close()
    d.store.close()
    emit("complete", wall=sum(x[0] for x in parts), cpu=sum(x[1] for x in parts),
         inclusive_wall=time.perf_counter() - started, inclusive_cpu=time.process_time() - cpu,
         hwm_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, pool=d.pool.stats)


def compare(reference, rows):
    for i, (a, b) in enumerate(zip(reference, rows, strict=True)):
        assert a["op"] == b["op"]
        for key in ("sha", "engine", "script", "state"):
            assert a.get(key) == b.get(key), (i, key, a.get(key), b.get(key))
        for j, (left, right) in enumerate(zip(a.get("proof", []), b.get("proof", []), strict=True)):
            if left != right:
                raise AssertionError(("First difference", i, j, left, right))


def run(args):
    if Path(str(args.db) + "-wal").exists():
        raise ValueError("Uncheckpointed input")
    args.out.mkdir()
    sha = file_sha(args.db)
    pin = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(FLAGS, PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))))
    reference, wires = None, {}
    for i, arm in enumerate("ABCD" if args.plan == "short" else "ABCDDCBA", 1):
        assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == pin
        subprocess.run(["git", "diff", "--exit-code", pin, "--", "src", "scripts"], cwd=ROOT, check=True)
        mode = "compact" if arm in "CD" else "full"
        label = f"{i}{arm}"
        emit("start", trial=label, utc=time.strftime("%FT%TZ", time.gmtime()))
        env.update(G2_SLOT_RANKING=str(int(arm in "BD")), G2_PARALLEL_INPUT=mode)
        target = args.out / (label + ".jsonl")
        with tempfile.TemporaryDirectory(dir=args.out) as folder:
            copy = Path(folder) / "copy.sqlite"
            shutil.copyfile(args.db, copy)
            with target.open("x") as out, target.with_suffix(".err").open("x") as err:
                subprocess.run([sys.executable, __file__, args.plan, copy, "--arm", arm, "--pin", pin,
                                "--sha", sha], env=env, cwd=ROOT, stdout=out, stderr=err, check=True)
        rows = [json.loads(line) for line in target.read_text().splitlines()]
        assert rows[-1]["op"] == "complete"
        if reference is None:
            reference = rows
        compare(reference, rows)
        wire = [r["wire"] for r in rows if r["op"] == "part"]
        assert wire == wires.setdefault(mode, wire)
        emit("ok", trial=label, wall=rows[-1]["wall"], cpu=rows[-1]["cpu"], pool=rows[-1]["pool"])
    assert file_sha(args.db) == sha


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=PLANS)
    parser.add_argument("db", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--arm", choices=list("ABCD"))
    parser.add_argument("--pin")
    parser.add_argument("--sha")
    args = parser.parse_args()
    args.db = args.db.resolve()
    if not __debug__ or bool(args.arm) == bool(args.out):
        parser.error("Use assertions and --out for a new series")
    if args.arm:
        measure(args)
    else:
        args.out = args.out.resolve()
        run(args)
