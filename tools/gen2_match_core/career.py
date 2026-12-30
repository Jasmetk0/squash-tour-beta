"""Play the start of one FAX career and list the root of every saved revision.

Run it with the ``beta_engine`` of each source tree on ``PYTHONPATH``. Equal
``identity`` values mean equal commands, results, roots and final state. The
database can then be replayed in full with ``tools/measure_gen2_replay_memory.py``.

    PYTHONPATH=$TREE/src:$TREE python tools/gen2_match_core/career.py v2 out.sqlite --target 64
"""

import argparse
import json
import time
from contextlib import closing
from pathlib import Path


def play(contract, db, target):
    from tools import bench_fax_v03_full_season as bench

    bench.configure_benchmark_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import native_creation

    create, step = native_creation.create, bench._exec_and_save
    commands = []

    def creating(*args, **kwargs):
        if contract == "v1":
            kwargs["weekly_rng"] = None  # checkpoint.v1
        return create(*args, **kwargs)

    def stepping(rt, action, command_id, **kwargs):
        ordinal = rt.cp.week.ordinal
        result = step(rt, action, command_id, **kwargs)
        commands.append(
            (ordinal, action, command_id, rt.head_root, canonical_hash(result))
        )
        return result

    native_creation.create, bench._exec_and_save = creating, stepping
    report = bench.run_benchmark(
        sport_rng_v3=contract == "v3",
        target_ordinal=target,
        db_path=db,
        verbose=False,
        verify_reopen_restore=False,
    )
    return {
        "identity": canonical_hash(
            {"commands": commands, "state": report["saved_state_digest"]}
        ),
        "head_root": report["integrity"]["final_head_root"],
        "commands": len(commands),
        "counts": report["sporting_counts"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", choices=("v1", "v2", "v3"))
    parser.add_argument("db", type=Path)
    parser.add_argument("--target", type=int, default=64)
    args = parser.parse_args()
    wall, cpu = time.perf_counter(), time.process_time()
    result = play(args.contract, args.db, args.target)
    result |= {
        "contract": args.contract,
        "wall_s": round(time.perf_counter() - wall, 1),
        "cpu_s": round(time.process_time() - cpu, 1),
    }
    print(json.dumps(result))


if __name__ == "__main__":
    main()
