"""EXPERIMENT — DO NOT MERGE. Verify D/G, then repeat unprofiled D/G/G/D across real restarts."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace

from experiment_gen2_restart_profile import (
    BASE,
    PLANS,
    close,
    driver,
    elapsed,
    head,
    mark,
)
from experiment_gen2_slot_matrix import ROOT, digest, emit, file_sha, state


def observe(pool):
    """Only proof runs observe the JSON in transit."""
    def capture(slot, items, wire, chunks, texts):
        from beta_engine.experiment_gen2.parallel_slots import SlotWorkerInput

        ids = [m.match_id for m in items]
        assert chunks == [ids[i::4] for i in range(4) if ids[i::4]]
        assert tuple(items) == slot.remaining and set(ids) == set(texts)
        assert wire == SlotWorkerInput.from_slot(slot, items).model_dump_json()
        pool.sent = (wire, ids, chunks, texts)

    pool.observer = capture


def compare_bytes(args, key, text):
    path = args.reference / key
    raw = text.encode()
    if args.record:
        with path.open("xb") as out:
            out.write(raw)
    elif path.read_bytes() != raw:
        raise AssertionError(("First differing bytes", args.label, key))
    return [len(raw), digest(text)]


def evidence(args, rt, number, idx, *, reopened=False, pool=None):
    """Compare every byte at like boundaries, including the complete canonical event across Save."""
    from beta_engine.experiment_gen2.ledger import u_text

    event = rt.cp.events[idx]
    key = rt.windows["cp.events"].digests[idx]
    canonical = rt.store.get_blob(key)
    assert digest(canonical) == key and u_text(event.model_dump(mode="json")) == canonical
    if reopened:
        assert canonical.encode() == (args.reference / f"{number}-event").read_bytes()
    else:
        compare_bytes(args, f"{number}-event", canonical)
    replies = {}
    wire_record = None
    if pool is not None:
        wire, ids, chunks, replies = pool.sent
        assert ids == [m.match_id for m in event.accepted if m.match_id in replies]
        wire_record = {"input": compare_bytes(args, f"{number}-wire", wire), "ids": ids, "chunks": chunks,
                       "output_bytes": sum(len(t.encode()) for t in replies.values())}
    matches = []
    for i, match in enumerate(event.accepted):
        text = match.model_dump_json()
        assert replies.get(match.match_id, text) == text
        assert match.result.rally_log.events and match.result.timeline_log and match.result.stamina_log
        suffix = "-reopened" if reopened else ""
        matches.append([match.match_id, *compare_bytes(args, f"{number}-match-{i}{suffix}", text)])
    assert [r[0] for r in matches] == sorted({r[0] for r in matches}) and not event.remaining
    return {"number": number, "reopened": reopened, "snapshot": event.snapshot_fingerprint, "matches": matches,
            "event": [len(canonical.encode()), key], "wire": wire_record}


def child(args):
    from beta_engine.experiment_gen2.ledger import u_text

    name, number, first, second = PLANS[args.plan][:4]
    resume = args.saved is not None
    start = mark()
    d = driver(args.plan, args.db)
    opened = mark()
    try:
        assert d.rt.tagged_events == (args.arm == "G")
        before = state(d.rt)
        assert not resume or before == args.saved
        opening = {"state": before, "timing": elapsed(start, opened), "opened_at": opened[0],
                   "semantic": d.rt.timers["open"], "io": d.store.counters.as_dict()}
        records = []
        if resume:
            # No writes or recovery at open. Hash after stopping the restart clock.
            assert not d.store.counters.blobs_written
            opening["sqlite"] = file_sha(args.db)
            if args.proof:
                records.append(evidence(args, d.rt, number, -1, reopened=True))
            number += 1
        if args.proof:
            observe(d.pool)
        begin = mark()
        rec = d.step("next-slot", f"{name}-slot-{number}")
        step = mark()
        accepted = state(d.rt)
        d.save(rec)
        saved = mark()
        after = state(d.rt)
        pool = d.pool.stats
        assert pool["matches"] == (second if resume else first) and pool["slots"] == 1
        assert pool["restarts"] == pool["parent_fallback"] == 0
        assert accepted[2:] == after[2:] and (d.pool.observer is not None) == args.proof
        receipt = d.rt.state.receipts[-1]
        assert receipt.result["checkpoint_fingerprint"] == after[2]
        if resume and not args.proof:
            # Keep diagnostics outside the measured continuation as well.
            records.append(evidence(args, d.rt, number - 1, -2, reopened=True))
        if args.proof or resume:
            records.append(evidence(args, d.rt, number, -1, pool=d.pool if args.proof else None))
        result = {"open": opening, "accepted": accepted, "saved": after, "slot": elapsed(begin, step),
                  "save": elapsed(step, saved), "pool": pool, "evidence": records,
                  "request": digest(u_text(receipt.request)), "result": digest(u_text(receipt.result)),
                  "preview": receipt.request["expected_preview_fingerprint"], "finished_at": saved[0]}
    finally:
        close(d)
    print(json.dumps(result, separators=(",", ":")))


def invoke(env, **data):
    # All variable data travel on stdin. The executable, module and argv are fixed.
    result = subprocess.run([sys.executable, "-m", "experiment_gen2_restart", "--child"],
                            input=json.dumps(data).encode(), cwd=ROOT, env=env, stdout=subprocess.PIPE, check=True)
    return json.loads(result.stdout)


def comparable(trial, proof):
    for phase in ("first", "next"):
        record = trial[phase]
        yield record["open"]["state"], record["open"].get("sqlite")
        yield tuple(record[key] for key in ("accepted", "saved", "request", "result", "preview"))
        yield {key: value for key, value in record["pool"].items() if key not in {"seconds", "worker_hwm_mb"}}
        if proof or phase == "next":
            for event in record["evidence"]:
                yield event if proof else {**event, "wire": None}


def series(args):
    sha, pin = file_sha(args.db), head()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "BETA_ENGINE_"))}
    env.update(BASE, PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT / "scripts", ROOT))))
    emit("input", pin=pin, sha=sha, plan=args.plan, repeats=args.repeats, flags=BASE, script=file_sha(Path(__file__)))
    with tempfile.TemporaryDirectory() as reference:
        for iteration in range(args.repeats + 1):
            proof = iteration == 0
            for index, arm in enumerate("DG" if proof else "DGGD", 1):
                label = f"{iteration}-{index}{arm}"
                assert head() == pin
                subprocess.run(["git", "diff", "--exit-code", "HEAD", "--", "src", "scripts", "tests"],
                               cwd=ROOT, check=True)
                env["G2_CP_TAGGED"] = str(int(arm == "G"))
                emit("start", label=label, utc=time.strftime("%FT%TZ", time.gmtime()))
                with tempfile.TemporaryDirectory() as folder:
                    db = shutil.copyfile(args.db, Path(folder) / "copy.sqlite")
                    assert file_sha(db) == sha
                    options = {"plan": args.plan, "db": str(db), "reference": reference, "arm": arm, "label": label,
                               "proof": proof, "record": proof and arm == "D"}
                    begin = time.perf_counter()
                    first = invoke(env, **options, saved=None)
                    assert not Path(str(db) + "-wal").exists()
                    resumed = invoke(env, **options, saved=first["saved"])
                    trial = {"label": label, "first": first, "next": resumed,
                             "through_restart": resumed["open"]["opened_at"] - begin}
                    if options["record"]:
                        baseline = trial
                    for i, (a, b) in enumerate(zip(comparable(baseline, proof), comparable(trial, proof), strict=True)):
                        if a != b:
                            emit("mismatch", **trial, index=i)
                            raise AssertionError(("First difference", label, i, a, b))
                    emit("verified", **trial)
    assert file_sha(args.db) == sha


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the experiment")
    if sys.argv[1:] == ["--child"]:
        data = SimpleNamespace(**json.load(sys.stdin))
        data.db, data.reference = Path(data.db), Path(data.reference)
        child(data)
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("plan", choices=PLANS)
        parser.add_argument("db", type=Path)
        parser.add_argument("--repeats", type=int, default=3, help="D/G/G/D blocks after the proof pair")
        args = parser.parse_args()
        if args.repeats < 0 or Path(str(args.db) + "-wal").exists():
            parser.error("Use a nonnegative block count and a checkpointed file")
        series(args)
