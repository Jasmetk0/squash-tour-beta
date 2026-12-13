"""Use #2161 unchanged for validation, timing, accounting and source copying."""
import argparse
import json
from pathlib import Path

from gen2_controlled_bench import matrix as m

EXPECTED_D = "6c25b8b53279f75753b8b87efe826b9e59451675"
EXPECTED_G = "99d337efcb17952e164f255e6ae2a5725cbfcf31"
MODES = {"D": "control", "G": "trial"}
SOURCE_ENV = m.environment
SOURCE_LAUNCH = m.launch


def launch(args, database, segment):
    def environment(settings, arm):
        tree, env = SOURCE_ENV(settings, arm)
        env.update(G2_CPP_CANONICAL="on", G2_SERIAL_RESULT_BYTES="1", G2_CPP_SEGMENT_DRAWS="off")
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
    if args.order != "DGGD":
        raise ValueError("Unexpected arm order")
    return args


def prepare(args):
    pins = {"control": EXPECTED_D, "trial": EXPECTED_G, "schedule": m.SCHEDULE}
    for path, digest in pins.items():
        if m.commit(args.trees / path) != digest:
            raise RuntimeError(f"Incorrect source {path}")
    # Script directories can shadow the explicit benchmark's helper package.
    # Require both parts of the measured DEFFED harness before any preparation.
    if m.sha(Path(m.__file__)) != "ec15845d32a4445ab1dee704a2a6cd25fb62e1eb94491a21e40c698efb4cce08":
        raise RuntimeError("Unexpected benchmark matrix")
    if m.sha(m.SEGMENT) != "7433e5988beb5ee7215d55eafac8c47cca56a007f2c35a62a7d38e38c4e7a40e":
        raise RuntimeError("Missing the measured serial writer instrumentation")
    print("SERIAL_HARNESS", m.__file__, m.SEGMENT, flush=True)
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


def check_counter(report, phase):
    stats = report[phase]
    if min(stats.get("reused_results", 0), stats.get("calls", 0)) <= 0:
        raise RuntimeError(f"Missing byte reuse or compiled writer {stats}")
    if stats.get("segment_draws", 0):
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
            check_counter(report, phase)
            actual = {k: report[phase].get(k, 0) for k in ("bytes", "calls", "reused_results", "fallback")}
            if samples.setdefault(phase, actual) != actual:
                raise RuntimeError(f"Different encoding counters for {phase}")
        print("PROOF", trial, "exact commands matches Saved roots and restart", flush=True)
    if m.sha(source) != args.input_hash:
        raise RuntimeError("Input mutated")
    print("VERIFIED", args.order, args.input_hash)


if __name__ == "__main__":
    main()
