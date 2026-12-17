"""Measure exact synthetic Turn Pro self-view computation, not full startup/replay.

Run the same script and Python in separate baseline/candidate worktrees with
their respective src directories on PYTHONPATH. Alternate A/B/B/A. Timing
excludes interpreter/import, fixture construction, GC and serialization;
the latter is used for a cross-leg byte-for-byte result digest.
"""

import argparse
import gc
import hashlib
import json
import platform
import time

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.turn_pro_perception import (
    SelfPerceptionPolicy,
    _normal,
    default_self_perception_policy,
    perceive_self,
)


def cases(count):
    base = default_self_perception_policy()
    alternate = SelfPerceptionPolicy.model_validate({
        **base.model_dump(), "model_id": "synthetic-β", "weekly_error_sd": 0.0,
    })
    for i in range(count):
        yield {
            "policy": (base, alternate)[i % 2],
            "run_id": ("run-a", "run-ž")[i % 2],
            "player_id": f"player-{i}",
            "attributes": tuple(
                (name, (i * 37 + idx * 7 + idx * i) % 201 if i % 3 else i % 201)
                for idx, name in enumerate(CANONICAL_PLAYER_ATTRIBUTES)
            ),
            "seed": -5 if i % 2 else 123058,
            "week_ordinal": i % 57,
            "ambition": None if i % 2 else 0.46,
            "professionalism": None if i % 3 else 0.0,
        }


def measure(rows):
    gc.collect()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    observations = [perceive_self(**row) for row in rows]
    elapsed_cpu = time.process_time_ns() - cpu
    elapsed_wall = time.perf_counter_ns() - wall
    rendered = "\n".join(item.model_dump_json() for item in observations)
    return {
        "cpu_s": elapsed_cpu / 1e9,
        "wall_s": elapsed_wall / 1e9,
        "sha256": hashlib.sha256(rendered.encode()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", default=1000, type=int)
    args = parser.parse_args()
    if not 1 <= args.players <= 1000:
        parser.error("--players must be in [1,1000]")
    rows = tuple(cases(args.players))
    _normal.cache_clear()
    cold, warm = measure(rows), measure(rows)
    if cold["sha256"] != warm["sha256"]:
        raise ValueError("Cold/warm observations differ")
    print(json.dumps({"players": args.players, "python": platform.python_version(),
                      "cold": cold, "warm": warm}, indent=2))


if __name__ == "__main__":
    main()
