"""EXPERIMENT — DO NOT MERGE. Verify D/E bytes first, then time clean D/E/E/D with true restarts.

Use one checkpointed SQLite per plan. A trial owns its SQLite and both interpreters.
The uninstrumented trials read and compare match evidence only after the restart clock stops.
"""

from __future__ import annotations

import argparse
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

from experiment_gen2_slot_matrix import FLAGS, ROOT, digest, emit, file_sha, state

# population, editions, draw, action prefix, round, matches computed, following round
PLANS = {
    "partial": (32, 2, 4, "s0w6", 1, 3, 2),
    "late": (1040, 16, 8, "s1w6", 1, 64, 32),
    "semi": (1040, 16, 8, "s0w11", 2, 32, 16),
}


def mark():
    return time.perf_counter(), time.process_time(), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def elapsed(start, end):
    return {"wall": end[0] - start[0], "cpu": end[1] - start[1], "hwm_kib": end[2]}


def flags(arm):
    return dict(FLAGS, G2_PARALLEL_INPUT="compact", G2_SLOT_RANKING="1",
                G2_PARALLEL_DECODE="batch" if arm == "D" else "ready")


def environment(arm):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    return dict(env, **flags(arm), PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))))


def driver(args):
    from experiment_gen2_season import _Driver

    from beta_engine.experiment_gen2 import runtime_l5

    assert Path(runtime_l5.__file__).resolve().is_relative_to(ROOT)
    count, editions, size, *_ = PLANS[args.plan]
    d = _Driver(SimpleNamespace(store=args.db, editions=editions, size=size), io.StringIO())
    assert len(d.rt.health.players) == count and d.rt.recovery is None and d.rt.slot_ranking
    assert d.pool.compact_input and d.pool.workers == 4 and d.pool.mode == "json"
    assert d.pool.decode_ready == (args.arm == "E") and d.pool.observer is None
    return d


def close(d):
    d.pool.close()
    d.rt.close()
    d.store.close()


def prepare(args):
    assert args.plan in ("semi", "partial") and args.arm == "D"
    d = driver(args)
    start = state(d.rt)
    d.enter_due_editions(d.rt.cp.week.model_dump(mode="json"))
    if args.plan == "partial":
        d.save(d.step("next-match", "start-partial"))
        assert len(d.rt.cp.events[-1].remaining) == 3
    else:
        d.save(d.step("next-slot", "s0w11-slot-1"))
        assert len(d.rt.cp.events[-1].accepted) == 64
    end = state(d.rt)
    close(d)
    assert not Path(str(args.db) + "-wal").exists()
    emit("prepared", before=start, after=end, sha=file_sha(args.db), plan=args.plan, size=args.db.stat().st_size)


def capture_pool(d):
    """Only for untimed proof. Never install an observer that switches E to D."""
    from beta_engine.experiment_gen2.parallel_slots import SlotPool

    class Capture(SlotPool):
        def _slot_json(self, slot, items):
            self.wire = super()._slot_json(slot, items)
            self.replies = {}
            self.ids = [s.match_id for s in items]
            return self.wire

        def _run_chunks(self, wire, chunks):
            assert not self.decode_ready
            replies, missing = super()._run_chunks(wire, chunks)
            self.replies.update(replies)
            return replies, missing

        def _decode_chunk(self, chunk, pairs):
            assert self.decode_ready
            self.replies.update(pairs)
            return super()._decode_chunk(chunk, pairs)

    d.pool.close()
    d.pool = d.store.slot_pool = Capture(4)


def evidence(args, number, event, capture=None):
    """Direct byte equality including logs. No extra production transport or serialization."""
    from beta_engine.experiment_gen2.ledger import u_text

    reopened = args.phase == "resume" and number == PLANS[args.plan][4]

    def check(key, text):
        data = text.encode("utf-8")
        path = args.reference / f"{number}-{key}"
        if reopened:
            # L5 stores sorted U-form JSON. In-memory mapping order can change
            # after restart. Compare all bytes at like boundaries, and the
            # complete canonical values across the persistence boundary.
            assert u_text(json.loads(path.read_bytes())) == u_text(json.loads(data)), (number, key)
            path = path.with_suffix(".reopened")
        if args.record:
            with path.open("xb") as f:
                f.write(data)
        elif path.read_bytes() != data:
            raise AssertionError(("First differing bytes", args.label, path.name))
        return len(data), digest(text)

    results = []
    for i, match in enumerate(event.accepted):
        mid = match.match_id
        text = match.model_dump_json()
        if capture is not None and mid in capture.replies and capture.replies[mid] != text:
            raise AssertionError(("Raw differs from accepted", args.label, number, mid))
        assert match.result.rally_log.events and match.result.timeline_log and match.result.stamina_log
        results.append([mid, *check(f"match-{i}", text)])
    ids = [r[0] for r in results]
    assert ids == sorted(set(ids)) and not event.remaining
    if capture is not None:
        assert set(capture.ids) == set(capture.replies) <= set(ids)
        assert len(capture.replies) == capture.stats["matches"]
        emit("wire", number=number, input=check("wire", capture.wire), ids=capture.ids,
             output_bytes=sum(len(v.encode()) for v in capture.replies.values()))
    emit("matches", number=number, reopened=reopened, snapshot=event.snapshot_fingerprint, results=results)


def play(args):
    _, _, _, name, number, first, second = PLANS[args.plan]
    resume = args.phase == "resume"
    start = mark()
    d = driver(args)
    before = state(d.rt)
    opened = mark()
    emit("open", state=before, timing=elapsed(start, opened), opened_at=opened[0])
    if resume:
        assert before == json.loads(args.saved)
        evidence(args, number, d.rt.cp.events[-1])
        number += 1
    if args.proof:
        capture_pool(d)
    begin = mark()
    record = d.step("next-slot", f"{name}-slot-{number}")
    step = mark()
    d.save(record)
    save = mark()
    after = state(d.rt)
    pool = d.pool.stats
    assert pool["matches"] == (second if resume else first) and pool["slots"] == 1
    assert pool["restarts"] == pool["parent_fallback"] == 0
    assert d.pool.observer is None
    if args.proof or resume:
        evidence(args, number, d.rt.cp.events[-1], d.pool if args.proof else None)
    close(d)
    end = mark()
    emit("save", state=after, slot=elapsed(begin, step), save=elapsed(step, save),
         through_close=elapsed(start, end), pool=pool)


def invoke(args, db, phase, env, *extra):
    result = subprocess.run([sys.executable, __file__, args.plan, str(db), "--phase", phase, *extra],
                            cwd=ROOT, env=env, stdout=subprocess.PIPE, check=True)
    return [json.loads(line) for line in result.stdout.splitlines()]


def comparable(rows):
    for row in rows:
        if row["op"] in {"matches", "wire"}:
            yield row
        else:
            yield row["op"], row["state"]
            if row["op"] == "save":
                yield {k: v for k, v in row["pool"].items() if k not in ("seconds", "worker_hwm_mb")}


def compare(ref, rows, label):
    for i, (a, b) in enumerate(zip(comparable(ref), comparable(rows), strict=True)):
        if a != b:
            raise AssertionError(("First difference", label, i, a, b))


def series(args, sha, pin):
    args.out.mkdir()
    with tempfile.TemporaryDirectory() as temp:
        reference = Path(temp)
        for stage, arms in (("proof", "DE"), ("clean", "" if args.plan == "partial" else "DEED")):
            for i, arm in enumerate(arms, 1):
                label = f"{stage}-{i}{arm}"
                assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip() == pin
                subprocess.run(["git", "diff", "--exit-code", pin, "--", "src", "scripts"], cwd=ROOT, check=True)
                emit("start", label=label, utc=time.strftime("%FT%TZ", time.gmtime()))
                extra = ["--arm", arm, "--label", label, "--reference", str(reference)]
                if stage == "proof":
                    extra.append("--proof")
                    if i == 1:
                        extra.append("--record")
                env = environment(arm)
                with tempfile.TemporaryDirectory() as folder:
                    db = shutil.copyfile(args.db, Path(folder) / "copy.sqlite")
                    assert file_sha(db) == sha
                    trial = time.perf_counter()
                    first = invoke(args, db, "play", env, *extra)
                    saved = first[-1]["state"]
                    assert not Path(str(db) + "-wal").exists()
                    restarted = invoke(args, db, "resume", env, *extra, "--saved", json.dumps(saved))
                    through_next = time.perf_counter() - trial
                rows = first + restarted
                (args.out / f"{label}.json").write_text(json.dumps(rows))
                if i == 1:
                    baseline = rows
                compare(baseline, rows, label)
                if stage == "proof":
                    if i == 1:
                        clean_ref = [r for r in rows if r["op"] != "wire" and not (
                            r["op"] == "matches" and r["number"] == PLANS[args.plan][4] and not r["reopened"]
                        )]
                else:
                    compare(clean_ref, rows, label)
                emit("verified", label=label, flags=flags(arm), records=rows,
                     through_restart=restarted[0]["opened_at"] - trial, through_next=through_next)
    assert file_sha(args.db) == sha


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", choices=PLANS)
    parser.add_argument("db", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--out", type=Path)
    mode.add_argument("--prepare", type=Path)
    mode.add_argument("--phase", choices=("prepare", "play", "resume"))
    parser.add_argument("--arm", default="D", choices=("D", "E"))
    parser.add_argument("--label")
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--saved")
    parser.add_argument("--proof", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    args.db = args.db.resolve()
    if not __debug__ or Path(str(args.db) + "-wal").exists():
        parser.error("Use assertions and a checkpointed file")
    if args.phase:
        assert all(os.environ[k] == v for k, v in flags(args.arm).items())
        if args.phase == "prepare":
            prepare(args)
        else:
            play(args)
    else:
        pin = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        sha = file_sha(args.db)
        emit("input", pin=pin, sha=sha, plan=args.plan, script=file_sha(Path(__file__)))
        if args.prepare:
            with args.prepare.open("xb") as out, args.db.open("rb") as source:
                shutil.copyfileobj(source, out)
            for record in invoke(args, args.prepare.resolve(), "prepare", environment("D")):
                print(json.dumps(record))
        else:
            series(args, sha, pin)
