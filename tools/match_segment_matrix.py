"""Use #2161 unchanged for validation, timing, accounting and source copying."""
import argparse
import json
import os
from pathlib import Path
import sys

from gen2_controlled_bench import matrix as m

EXPECTED_D = "7692fbb336c1ffcc3de65eb4d0784f37f6663db2"
EXPECTED_E = "5e719817e4905073b22b2e4ec53c7effcb441ecc"
MODES = {"D": "control", "E": "trial", "S": "trial", "V": "trial", "X": "trial", "Y": "trial"}
SOURCE_ENV = m.environment
SOURCE_LAUNCH = m.launch


def launch(args, database, segment):
    # X used the batch in the game and only Python during the replay, Y is the reverse.
    def environment(settings, arm):
        tree, env = SOURCE_ENV(settings, arm)
        env.update(G2_CPP_CANONICAL="on", G2_SERIAL_RESULT_BYTES="1", G2_CPP_SEGMENT_DRAWS="off")
        if arm == "V":
            env["G2_CPP_SEGMENT_DRAWS"] = "verify"
        if arm == "E" or (arm == "X" and segment.weeks) or (arm == "Y" and not segment.weeks):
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
    if not args.order.startswith("D") or set(args.order) - set(MODES):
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
    metadata["trial_sha256"] = m.sha(Path(__file__))
    report = json.dumps(metadata, indent=2, default=str)
    (args.out / "settings.json").write_text(report + "\n")
    print("PINNED", json.dumps(metadata, default=str), flush=True)
    return source


def check_counter(report, arm, phase):
    stats = report[phase]
    if min(stats.get("reused_results", 0), stats.get("calls", 0)) <= 0:
        raise RuntimeError(f"Missing byte reuse or compiled writer {stats}")
    active = arm in ("E", "V") or arm == ("X" if phase == "pool" else "Y")
    samples = stats.get("segment_draws", 0)
    if active != bool(samples) or samples % 7:
        raise RuntimeError(f"Unexpected segment sample count {stats}")
    if arm == "V" and samples != stats.get("segment_verified", 0):
        raise RuntimeError("At least one sample was not verified")


def main():
    args = settings()
    source = prepare(args)
    baseline = None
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
        print("PROOF", trial, "exact commands matches Saved roots and restart", flush=True)
    if m.sha(source) != args.input_hash:
        raise RuntimeError("Input mutated")
    print("VERIFIED", args.order, args.input_hash)


if __name__ == "__main__":
    main()
