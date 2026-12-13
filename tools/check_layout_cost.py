"""Compare only writer allocation policy. Timings exclude install and startup."""
import json
from pathlib import Path
import sys
import time

from beta_engine.experiment_gen2.native_encoding import LocalWriter, _load, active_writer
from scripts import benchmark_match_engine as bench


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def timed(operation):
    begin = time.perf_counter()
    result = operation()
    return time.perf_counter() - begin, result


def main():
    encoder = _load()
    inputs = bench.match_set()[:12]
    reference = [bench.production_match(*args) for args in inputs]
    keys = ["player_id", "score_before", "result", "week", "é", "a\x00b", "health", "id"]
    for value in [*keys, *reference]:
        assert encoder(value) == encoded(value)
    stats = {}
    counts = {"scalar": 0, "object": 0}

    def observe(value):
        counts["object" if type(value) in (dict, list, tuple) else "scalar"] += 1
        return encoder(value)

    with active_writer(LocalWriter(observe, True, stats)):
        assert bench.digest([bench.production_match(*args) for args in inputs]) == bench.digest(reference)
    assert stats["verified"] > 0

    def batch(values, repeats):
        return sum(len(encoder(value)) for _ in range(repeats) for value in values)

    def simulate():
        with active_writer(LocalWriter(encoder, False, {})):
            return [bench.production_match(*args) for args in inputs]

    matches, results = timed(simulate)
    assert bench.digest(results) == bench.digest(reference)
    keys_elapsed, small = timed(lambda: batch(keys, 40000))
    dump_elapsed, large = timed(lambda: batch(reference, 20))
    record = dict(label=sys.argv[1], keys=keys_elapsed, dumps=dump_elapsed, matches=matches,
                  contract=[bench.digest(results), counts, stats, small, large, len(inputs)])
    print("SAMPLE", json.dumps(record), flush=True)
    Path(sys.argv[2]).write_text(json.dumps(record), encoding="utf-8")


if __name__ == "__main__":
    main()
