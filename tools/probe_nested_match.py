"""Compare two fresh processes per pair on a fixed set of production snapshots."""
import cProfile
import json
import os
from pathlib import Path
import pstats
import resource
import statistics
import subprocess
import sys
import time
from types import SimpleNamespace


def workload():
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine
    from scripts import benchmark_match_engine as bench

    prepared = []
    for match_id, a, b, best_of, seed in bench.match_set():
        snap = bench._snapshot(bench.context_for(match_id, a, b, best_of), seed, None)
        prepared.append((snap, bench._effective(snap)))
    cases = []
    for snap, params in prepared:
        cases.append((MatchEngine(rng=DeterministicRng(snap.simulation_seed)), snap.context, params))
    return cases


def sample(label):
    from beta_engine.experiment_gen2.native_encoding import active_writer, configured_writer
    from scripts import benchmark_match_engine as bench

    profile = label.startswith("P")
    cases = workload()
    stats = {}
    writer = configured_writer(SimpleNamespace(serial_encoding_stats=stats))
    profiler = cProfile.Profile()
    with active_writer(writer):
        if profile:
            profiler.enable()
        wall, cpu = time.perf_counter(), time.process_time()
        out = [engine.simulate(context, **params) for engine, context, params in cases]
        wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
        if profile:
            profiler.disable()
    if stats.get("calls") != 13334 or len(out) != 24:
        raise RuntimeError(f"Unexpected workload {stats}")
    contract = bench.digest([item.model_dump(mode="json") for item in out])
    if contract != "2cad1b21a6f57587f2517756bf784f7caf653df237d63b605fce3ee3486bedf4":
        raise RuntimeError(f"Different production results {contract}")
    row = dict(label=label, wall=wall, cpu=cpu, rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               contract=contract, stats=stats)
    if profile:
        rows = pstats.Stats(profiler).stats
        row["top"] = [[Path(path).name, name, count, own, total]
                      for (path, _, name), (_, count, own, total, _) in
                      sorted(rows.items(), key=lambda item: -item[1][3])[:14]]
    return row


def driver():
    rows = []
    for pos, arm in enumerate("DGGDGDDGDG"):
        tree = Path("engines") / ("control" if arm == "D" else "trial")
        label = ("P" if pos >= 8 else str(pos + 1)) + arm
        raw = subprocess.check_output(
            [sys.executable, "-s", str(Path(__file__).resolve()), label],
            cwd=tree, text=True, env=dict(os.environ, G2_CPP_CANONICAL="on", PYTHONHASHSEED="0",
                                         BETA_ENGINE_MATCH_WORKERS="0", PYTHONPATH="src:."))
        row = json.loads(raw)
        print("MEASURE", json.dumps(row), flush=True)
        if rows and (rows[0]["contract"], rows[0]["stats"]) != (row["contract"], row["stats"]):
            raise RuntimeError("D/G outputs or encoding counters diverged")
        rows.append(row)
    Path("probes").mkdir()
    Path("probes/paired.json").write_text(json.dumps(rows, indent=2))
    changes = {}
    for key in ("wall", "cpu", "rss"):
        control, trial = [statistics.median(r[key] for r in rows[:8] if r["label"].endswith(a))
                          for a in "DG"]
        changes[key] = trial / control - 1
        print("MEDIAN", key, control, trial, changes[key])
    wins = 0
    for pos in range(0, 8, 2):
        pair = {r["label"][-1]: r["wall"] for r in rows[pos:pos+2]}
        wins += pair["G"] < pair["D"]
    # Screening controls runner use only. A passing probe is never integration evidence.
    proceed = wins >= 3 and max(changes["wall"], changes["cpu"]) < -0.005
    print("PAIR_WINS", wins, "PROCEED", proceed)
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print("integrate=" + str(proceed).lower(), file=out)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        driver()
    else:
        print(json.dumps(sample(sys.argv[1])))
