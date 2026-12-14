"""Short paired trial. No database or private payload is emitted."""

from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from statistics import mean
from types import SimpleNamespace
import zlib

from gen2_controlled_bench import matrix as m

PINS = {
    "control": "6c25b8b53279f75753b8b87efe826b9e59451675",
    "candidate": "ef2ee1b091c22e917c92f721ee6cf85a99685824",
    "schedule": "77ea3b7d5ae828e5d92f04505ee96d4d04e3b2db",
    "benchmark": "2be5d39e682824e14a43f304174f6880659f87dc",
}
ORIGINAL_ENVIRONMENT = m.environment
ORIGINAL_SUMMARY = m.summarize


def environment(args, arm):
    tree, env = ORIGINAL_ENVIRONMENT(args, arm)
    env.update(G2_CPP_CANONICAL="on", G2_SERIAL_RESULT_BYTES="1", G2_CPP_SEGMENT_DRAWS="off")
    env["G2_L5_FAST_BLOBS"] = "1" if arm == "H" else "0"
    return tree, env


def prepare(args):
    for name, sha in PINS.items():
        assert m.commit(args.trees / name) == sha
    assert m.SCHEDULE == PINS["schedule"]
    harness = args.trees / "benchmark/tools/gen2_controlled_bench"
    assert Path(m.__file__).resolve() == harness / "matrix.py", m.__file__
    assert m.SEGMENT == harness / "segment.py", m.SEGMENT
    expected = {
        "harness": "ec15845d32a4445ab1dee704a2a6cd25fb62e1eb94491a21e40c698efb4cce08",
        "segment": "7433e5988beb5ee7215d55eafac8c47cca56a007f2c35a62a7d38e38c4e7a40e",
    }
    observed = dict(harness=m.sha(Path(m.__file__)), segment=m.sha(m.SEGMENT))
    assert observed == expected, observed
    m.MODES = {"D": ("control", 0, "full", 0), "H": ("candidate", 0, "full", 0)}
    m.environment = environment
    m.summarize = verified_summary
    args.work.mkdir()
    args.out.mkdir()
    source = args.work / "native.sqlite"
    original = m.SEGMENT
    try:
        m.SEGMENT = Path(__file__).with_name("phase5_source.py").resolve()
        m.launch(args, source, m.Segment("D", "prepare", mode="prepare"))
    finally:
        m.SEGMENT = original
    assert not Path(str(source) + "-wal").exists()
    args.input_hash = m.sha(source)
    controls = m.metadata_for(args, PINS, source)
    controls["wrapper"] = m.sha(Path(__file__))
    controls["source_hook"] = m.sha(Path(__file__).with_name("phase5_source.py"))
    controls["schedule"] = m.sha(args.trees / "schedule/scripts/experiment_gen2_season.py")
    for field in expected:
        assert controls[field] == expected[field], (field, controls[field])
    print("SOURCE_HASH", args.input_hash, controls["segment"], controls["harness"])
    (args.out / "environment.json").write_text(json.dumps(controls, indent=2, default=str))
    return source


def verified_summary(args, trial, trace, processes):
    """Check all newly compressed payloads *after* the timed child processes exit."""
    weeks = ORIGINAL_SUMMARY(args, trial, trace, processes)
    path = args.work / f"{trial}.sqlite"
    source = args.work / "native.sqlite"
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
        existing = {key for key, in db.execute("SELECT digest FROM l5_blobs")}
    level = 3 if trial[-1] == "H" else 6
    large = size = packed = 0
    digest = hashlib.sha256()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        for key, body in db.execute("SELECT digest, body FROM l5_blobs ORDER BY digest"):
            raw = zlib.decompress(body)
            assert hashlib.sha256(raw).hexdigest() == key
            digest.update(bytes.fromhex(key))
            if key in existing:
                continue
            assert body == zlib.compress(raw, level if len(raw) >= 65536 else 6)
            if len(raw) >= 65536:
                large += 1
                size += len(raw)
                packed += len(body)
    assert large > 0
    report = dict(catalog=digest.hexdigest(), large=large, raw=size, packed=packed)
    (args.out / f"{trial}.storage.json").write_text(json.dumps(report, indent=2))
    return weeks


def observe(args, trial, rows):
    data = json.loads((args.out / f"{trial}.json").read_text())
    for key in ("pool", "replay_pool"):
        assert data[key]["calls"] > 0 and data[key]["reused_results"] > 0
        assert not data[key].get("segment_draws", 0)
    lines = (args.out / f"{trial}-{args.weeks}.jsonl").read_text().splitlines()
    replay, = [json.loads(x) for x in lines if x.startswith('{"op":"replay"')]
    assert replay["report"]["anchor"] == "not-used"
    storage = json.loads((args.out / f"{trial}.storage.json").read_text())
    proof = dict(catalog=storage["catalog"], weeks=[dict(m.proof(row, True), root=row["root"]) for row in rows],
                 replay=replay["report"])
    digest = hashlib.sha256(json.dumps(proof, sort_keys=True, allow_nan=False).encode()).hexdigest()
    stats = {k: data[k] for k in (
        "total_wall", "parent_cpu", "child_cpu", "tree_peak_kib", "parent_hwm_kib",
        "play_wall", "replay", "initial_open", "db_bytes", "peak_db_wal_bytes",
    )}
    stats.update(save=data["times"]["save"], slots=data["times"]["next-slot"],
                 preview=data["times"]["preview"], execute=data["times"]["execute"],
                 reopen=sum(data["cold_reopen"]))
    stats.update(packed=storage["packed"], without_save=stats["play_wall"]-stats["save"])
    return dict(trial=trial, times=stats, proof=digest, root=rows[-1]["root"], storage=storage,
                start=data["first"], end=data["end"], replay=replay["report"],
                commands=data["commands"], saves=data["saves"], matches=data["matches"])


def compare(first, second):
    return {name: round(100 * (second[name] / value - 1), 4)
            for name, value in first.items() if value}


def main():
    assert __debug__
    args = SimpleNamespace(
        trees=Path.cwd(), work=Path(os.environ["RUNNER_TEMP"]) / "gen2-pair", out=Path.cwd() / "data",
        population=256, width=52, editions=8, size=8, weeks=4, block=4, profile_next=False,
    )
    source = prepare(args)
    report = []
    baseline = None
    for index, arm in enumerate("DHHD", 1):
        trial = f"{index}{arm}"
        rows = m.run_trial(args, source, arm, trial)
        if baseline is None:
            baseline = rows
        else:
            m.compare(baseline, rows, roots=True)
        stats = observe(args, trial, rows)
        report.append(stats)
        assert m.sha(source) == args.input_hash and report[0]["proof"] == stats["proof"]
        print("PROOF", json.dumps(stats), flush=True)
    stats = [row["times"] for row in report]
    d = {k: mean((stats[0][k], stats[3][k])) for k in stats[0]}
    h = {k: mean((stats[1][k], stats[2][k])) for k in stats[1]}
    result = dict(input_sha256=args.input_hash, pins=PINS, runs=report, D=d, H=h,
                  percent=compare(d, h), pairs=[compare(stats[0], stats[1]), compare(stats[3], stats[2])])
    (args.out / "paired.json").write_text(json.dumps(result, indent=2))
    print("PAIRED", json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
