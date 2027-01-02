"""Time the match kernel alone and fingerprint every complete result.

One process measures one source tree: the ``beta_engine`` found on ``PYTHONPATH``.
``replay`` runs what a full Replay runs, the Python generators, rounding and
encoder. ``fast`` runs what a live step of the ``fast`` profile runs.

    PYTHONPATH=$TREE/src:$TREE python tools/gen2_phase2/match_kernel.py legacy replay

The fingerprint covers ``model_dump_json()`` of every match in order, so it holds
each rally, segment, timeline event, stamina transition, hash and seed.
"""

import argparse
import cProfile
import hashlib
import json
import os
import pstats
import statistics
import sys
import time
from pathlib import Path
from types import SimpleNamespace


def settings(backend):
    fast = {"fast": "on", "verify": "verify"}.get(backend, "off")
    return {
        "SQUASH_GEN2_NATIVE_MATCH_RNG": {"fast": "1", "verify": "verify"}.get(
            backend, "0"
        ),
        "SQUASH_GEN2_CPP_CANONICAL": fast,
        "G2_CPP_CANONICAL": fast,
        "SQUASH_COMPILED_CANONICAL": "off",
    }


def cases():
    from scripts import benchmark_match_engine as bench
    from tools import bench_match_engine as hot

    made = [
        bench._snapshot(bench.context_for(*x[:-1]), x[-1], None)
        for x in bench.match_set()
    ]
    # The second set varies stamina, gameplans and readiness, which the first leaves at defaults.
    return made, list(hot.build_cases(24))


def play(snapshots):
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine

    return [
        MatchEngine(DeterministicRng(x.simulation_seed)).simulate(
            x.context,
            log_anchor_hash=x.snapshot_hash,
            effective_match_timing=x.effective_match_timing,
            effective_match_stamina=x.effective_match_stamina,
            rally_calibration_profile=x.rally_calibration_profile,
            effective_match_gameplans=x.effective_match_gameplans,
            effective_rally_rules=x.effective_rally_rules,
            effective_match_health=x.effective_match_health,
        )
        for x in snapshots
    ]


def fingerprint(results):
    digest, rallies = hashlib.sha256(), 0
    for result in results:
        data = result.model_dump_json().encode()
        digest.update(len(data).to_bytes(8, "big") + data)
        rallies += len(result.rally_log.events)
    return {"matches": len(results), "rallies": rallies, "sha256": digest.hexdigest()}


def serve(snapshots):
    """Play the asked match on request, so that two trees can take turns."""

    for line in sys.stdin:
        started = time.process_time_ns()
        result = play([snapshots[int(line)]])
        spent = time.process_time_ns() - started
        print(spent, fingerprint(result)["sha256"], flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", choices=("legacy", "v3"))
    parser.add_argument("backend", choices=("replay", "fast", "verify"))
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--profile", type=int, default=0, metavar="ROWS")
    parser.add_argument("--sort", default="tottime")
    parser.add_argument("--serve", action="store_true", help="used by compare.py")
    args = parser.parse_args()
    os.environ.update(settings(args.backend))

    import beta_engine
    from beta_engine.core import numerics_v3
    from beta_engine.domain.canonical_records import internal_step
    from beta_engine.domain.players.sport_rng_v3 import VERSION, selected_stream
    from beta_engine.experiment_gen2.match_rng import active_match_rng
    from beta_engine.experiment_gen2.native_encoding import (
        active_writer,
        configured_writer,
    )
    from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

    stream = (
        selected_stream(VERSION, 803, numerics_v3.VERSION)
        if args.contract == "v3"
        else None
    )
    first, second = cases()
    snapshots = first + second
    writer = configured_writer(SimpleNamespace(serial_encoding_stats={}))
    if (writer is None) != (args.backend == "replay"):
        raise RuntimeError("Unexpected writer for this backend")
    replay = args.backend == "replay"
    internal_step.set(True)
    with (
        active_writer(writer),
        active_match_rng(stream=stream, replay=replay),
        paused_cyclic_gc(),
    ):
        if args.serve:
            return serve(snapshots)
        proof = fingerprint(play(snapshots))
        samples = []
        for _ in range(args.repeats):
            started = time.process_time_ns()
            results = play(snapshots)
            samples.append((time.process_time_ns() - started) / 1e6 / len(snapshots))
            if fingerprint(results) != proof:
                raise RuntimeError("Repeated matches differ")
            del results
        if args.profile:
            with cProfile.Profile() as profile:
                play(snapshots)
            pstats.Stats(profile, stream=sys.stderr).sort_stats(args.sort).print_stats(
                args.profile
            )
    print(
        json.dumps(
            {
                "tree": str(Path(beta_engine.__file__).parents[2]),
                "contract": args.contract,
                "backend": args.backend,
                "cpu_ms_per_match": round(statistics.median(samples), 3),
                "samples": [round(x, 3) for x in samples],
                **proof,
            }
        )
    )


if __name__ == "__main__":
    main()
