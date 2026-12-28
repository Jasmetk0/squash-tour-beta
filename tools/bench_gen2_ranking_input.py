"""Isolated K-22 fingerprint experiment. Never selects a production algorithm."""

import argparse
import hashlib
import heapq
import json
import tempfile
import time
import tracemalloc
from contextlib import closing
from pathlib import Path
from statistics import median
from types import SimpleNamespace

from beta_engine.experiment_gen2.runtime_l5 import _official_bytes
from tests.experiment_gen2.test_closed_ranking import RESULTS, append, result, runtime


def chunked(rt, kwargs, budget=65536):
    """Same projections and byte grammar as L5Runtime.ranking_input, normal inputs only."""
    if kwargs.get("disciplinary_zeros"):
        raise ValueError("Unsupported benchmark case")
    meta = kwargs["run_calendar"].to_metadata()
    closed, ids = rt.closed_result_texts(meta)
    active = sorted(
        (r.edition_id, r.player_id, _official_bytes(r.model_dump(mode="json")))
        for r in kwargs["results"] if r.edition_id not in ids
    )
    players = sorted(kwargs["players"], key=lambda p: p.player_id)
    state = hashlib.sha256(b'{"players":')
    state.update(_official_bytes([p.model_dump(mode="json") for p in players]))
    state.update(b',"results":[')
    block = bytearray()
    for i, (_, _, row) in enumerate(heapq.merge(closed, active, key=lambda x: x[:2])):
        if i:
            block.append(44)
        block.extend(row)
        if len(block) >= budget:
            state.update(block)
            block.clear()
    state.update(block)
    state.update(b'],"run_calendar":')
    state.update(_official_bytes(meta))
    state.update(b"}")
    return state.hexdigest()


def inputs():
    return dict(players=(), results=(), run_calendar=SimpleNamespace(to_metadata=lambda: {"width": 61}))


def measure(call, mode):
    if mode == "alloc":
        tracemalloc.start()
        try:
            digest = call()
            return digest, {"peak_bytes": tracemalloc.get_traced_memory()[1]}
        finally:
            tracemalloc.stop()
    start, cpu = time.perf_counter(), time.process_time()
    digest = call()
    return digest, {"wall_s": time.perf_counter() - start, "cpu_s": time.process_time() - cpu}


def check(call, expected, mode):
    digest, metrics = measure(call, mode)
    if digest != expected:
        raise ValueError("K-22 fingerprint mismatch")
    return metrics


def trial(path, count, mode):
    rt = runtime(path)
    with closing(rt.store):
        args = inputs()
        if count:
            append(rt, RESULTS, *(result(i, count=64) for i in range(count)))
        # Cold and extended projections are controls, outside the warm A/B comparison.
        expected, cold = measure(lambda: rt.ranking_input(args), mode)
        calls = {"A": lambda: rt.ranking_input(args), "B": lambda: chunked(rt, args)}
        for call in calls.values():
            if call() != expected:
                raise ValueError("Warm-up fingerprint mismatch")
        order = "ABBABAAB"
        samples = [check(calls[key], expected, mode) for key in order]
        medians = {
            key: {m: median(row[m] for k, row in zip(order, samples, strict=True) if k == key)
                  for m in samples[0]}
            for key in calls
        }
        append(rt, RESULTS, result(count, count=64))
        after, extended = measure(calls["A"], mode)
        if after == expected or calls["B"]() != after:
            raise ValueError("Extended projection drift")
        return {"mode": mode, "closed_rows": count * 64, "before": expected, "after": after,
                "cold_A": cold, "after_append_A": extended, "order": order,
                "warm": samples, "warm_medians": medians}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("time", "alloc"), default="time")
    options = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        for n in (0, 1, 16, 128, 512):
            print(json.dumps(trial(Path(folder) / f"{n}.sqlite", n, options.mode)), flush=True)
