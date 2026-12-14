"""Use #2161 unchanged for validation, timing, accounting and source copying."""
import argparse
import json
import os
from pathlib import Path
import sys

from gen2_controlled_bench import matrix as m

EXPECTED_D = "6c25b8b53279f75753b8b87efe826b9e59451675"
EXPECTED_E = "5c8df0689457e68bb11fd31630ee317cb44bfb07"
MODES = {"D": "control", "E": "trial"}
SOURCE_ENV = m.environment
SOURCE_LAUNCH = m.launch


def launch(args, database, segment):
    def environment(settings, arm):
        tree, env = SOURCE_ENV(settings, arm)
        env.update(G2_CPP_CANONICAL="on", G2_SERIAL_RESULT_BYTES="1", G2_CPP_SEGMENT_DRAWS="off")
        if arm == "E":
            env["G2_CPP_SEGMENT_DRAWS"] = "on"
        return tree, env

    m.environment = environment
    try:
        return SOURCE_LAUNCH(args, database, segment)
    finally:
        m.environment = SOURCE_ENV


def settings():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trees", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--order", required=True)
    for name in ("width", "population", "weeks", "size", "editions", "block"):
        parser.add_argument("--" + name, required=True, type=int)
    args = parser.parse_args()
    args.profile_next = False
    args.work, args.out, args.trees = args.work.resolve(), args.out.resolve(), args.trees.resolve()
    args.work.mkdir(exist_ok=False, parents=True)
    args.out.mkdir(exist_ok=False, parents=True)
    m.MODES = {key: (folder, 0, "full", 0) for key, folder in MODES.items()}
    m.launch = launch
    if args.order != "DEED":
        raise ValueError("Unexpected arm order")
    return args


def prepare(args):
    pins = {"control": EXPECTED_D, "trial": EXPECTED_E, "schedule": m.SCHEDULE}
    for path, digest in pins.items():
        if m.commit(args.trees / path) != digest:
            raise RuntimeError(f"Incorrect source {path}")
    source = args.work / "native.sqlite"
    launch(args, source, m.Segment("D", "prepare", mode="prepare"))
    if Path(str(source) + "-wal").exists():
        raise RuntimeError("Input not checkpointed")
    args.input_hash = m.sha(source)
    metadata = m.metadata_for(args, pins, source)
    metadata["same_bytes_as_49173180122"] = args.input_hash == "c93fa53de961d4e036c6abe8027f46917eab18a3f07aa673c3bae89f4b42a524"
    metadata["trial_sha256"] = m.sha(Path(__file__))
    report = json.dumps(metadata, indent=2, default=str)
    (args.out / "settings.json").write_text(report + "\n")
    print("PINNED", json.dumps(metadata, default=str), flush=True)
    return source


def check_counter(report, arm, phase):
    stats = report[phase]
    if min(stats.get("reused_results", 0), stats.get("calls", 0)) <= 0:
        raise RuntimeError(f"Missing byte reuse or compiled writer {stats}")
    active = arm == "E"
    samples = stats.get("segment_draws", 0)
    if active != bool(samples) or samples % 7:
        raise RuntimeError(f"Unexpected segment sample count {stats}")


def main():
    args = settings()
    source = prepare(args)
    baseline = None
    samples = {}
    for index, arm in enumerate(args.order, start=1):
        trial = f"{index}{arm}"
        weeks = m.run_trial(args, source, arm, trial)
        if baseline is None:
            baseline = weeks
        else:
            m.compare(baseline, weeks, roots=True)
        report = json.loads((args.out / f"{trial}.json").read_text())
        for phase in ("pool", "replay_pool"):
            check_counter(report, arm, phase)
            if arm == "E":
                total = report[phase]["segment_draws"]
                if samples.setdefault(phase, total) != total:
                    raise RuntimeError(f"Different draw count for {phase}")
        if (report["commands"], report["matches"], report["saves"]) != (290, 342, 194):
            raise RuntimeError("Unexpected dense route")
        if samples and samples["pool"] != samples["replay_pool"]:
            raise RuntimeError("Replay draw count differs from play")
        records = (args.out / f"{trial}-{args.weeks}.jsonl").read_text().splitlines()
        replay, = [r["report"] for r in m.records([json.loads(s) for s in records if s.startswith('{"op":')], "replay")]
        if replay["anchor"] != "not-used":
            raise RuntimeError("Full replay required")
        import hashlib
        payload = json.dumps([m.proof(w, roots=True) for w in weeks], sort_keys=True, separators=(",", ":"))
        print("DENSE_PROOF", trial, hashlib.sha256(payload.encode()).hexdigest(),
              weeks[-1]["root"], replay["anchor"], flush=True)
        print("PROOF", trial, "exact commands matches Saved roots and restart", flush=True)
    if m.sha(source) != args.input_hash:
        raise RuntimeError("Input mutated")
    print("VERIFIED", args.order, args.input_hash)


if __name__ == "__main__":
    main()
