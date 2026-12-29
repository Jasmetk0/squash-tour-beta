"""Profile cold and repeat player observations with the actual v3 stream."""

from argparse import ArgumentParser
import hashlib
import json
from time import perf_counter_ns, process_time_ns
import tracemalloc

from beta_engine.core.numerics_v3 import VERSION
from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.players.sport_rng_v3 import SportStream
from beta_engine.domain.players.turn_pro_perception import perceive_self
from tools.rng_v3.decision_edges import ATTRS, MODEL


def sample(players, weeks, memory):
    stream = SportStream(version="sport-rng.v3", seed=55, numerics=VERSION)
    digest = hashlib.sha256()
    timings = []
    if memory:
        tracemalloc.start()
    with selected(stream):
        for week in range(weeks):
            start, cpu = perf_counter_ns(), process_time_ns()
            for index in range(players):
                pid = f"p{index}"
                row = perceive_self(policy=MODEL.perception, run_id="trial", player_id=pid,
                                    attributes=ATTRS, seed=55, week_ordinal=week, stream=stream.player(pid))
                digest.update(row.model_dump_json().encode())
            timings.append((perf_counter_ns() - start, process_time_ns() - cpu))
    result = dict(digest=digest.hexdigest(), wall_cpu_ns=timings)
    if memory:
        result["retained_peak_bytes"] = tracemalloc.get_traced_memory()
        tracemalloc.stop()
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--memory", action="store_true")
    args = parser.parse_args()
    print(json.dumps(sample(256, 8, args.memory)))
