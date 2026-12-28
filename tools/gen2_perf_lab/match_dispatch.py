"""Short paired sport-rng.v3 trial. Run in a fresh process with a verified build."""

import hashlib
import json
import os
from pathlib import Path
import platform
import time
from unittest.mock import patch

from scripts import benchmark_match_engine as bench

from beta_engine.core import numerics_v3
from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.rng import match_rng_source
from beta_engine.core.types import Seed, SeedScope
from beta_engine.domain.players.sport_rng_v3 import VERSION, selected_stream
from beta_engine.experiment_gen2.match_rng import FLAG, active_match_rng
from beta_engine.experiment_gen2.native_module import native_module


def _witness(results):
    logs = [(len(row["rally_log"]["events"]), len(row["timeline_log"]["events"]),
             len(row["stamina_log"]["transitions"])) for row in results]
    if len(logs) != 6 or any(min(counts) < 1 for counts in logs):
        raise RuntimeError("Missing complete match logs")
    return {"digest": bench.digest(results), "logs": logs}


def _verify(cases, stream):
    """Observe the actual seeds passed by MatchEngine, outside both timers."""
    with patch.dict(os.environ, {FLAG: "verify"}), active_match_rng(stream=stream):
        source = match_rng_source.get()
        seen = []

        def observe(seed):
            rng = source(seed)
            seen.append((seed.value, rng.seed))
            return rng

        token = match_rng_source.set(observe)
        try:
            results = [bench.production_match(*case) for case in cases]
        finally:
            match_rng_source.reset(token)
        parent = PortableRngV3(Seed(stream.seed))
        expected = [(seed, parent.branch(SeedScope.MATCH, "fixture", str(seed)).seed)
                    for *_, seed in cases]
        if seen != expected:
            raise RuntimeError("Unexpected v3 fixture stream")
        return _witness(results)


def _time(cases, stream, native, expected):
    mode, factory = ("1", native.match_rng_v3) if native is not None else ("0", PortableRngV3)
    with patch.dict(os.environ, {FLAG: mode}), active_match_rng(stream=stream):
        source = match_rng_source.get()
        if source.sport_rng != stream or source.make is not factory or source.verify:
            raise RuntimeError("Requested match RNG unavailable")
        cpu = time.process_time_ns()
        start = time.perf_counter_ns()
        results = [bench.production_match(*case) for case in cases]
        elapsed = time.perf_counter_ns() - start
        cpu = time.process_time_ns() - cpu
        if _witness(results) != expected:
            raise RuntimeError("Complete match output changed")
        return {"elapsed_ns": elapsed, "cpu_ns": cpu}


def trial():
    stream = selected_stream(VERSION, 803, numerics_v3.VERSION)
    cases = bench.match_set()[:6]
    with patch.dict(os.environ, SQUASH_GEN2_NATIVE="1", SQUASH_GEN2_CPP_CANONICAL="off"):
        module = native_module()
        expected = _verify(cases, stream)
        variants = {"python": None, "native": module}
        for backend in variants.values():
            _time(cases, stream, backend, expected)
        pairs = []
        for i in range(6):
            order = list(variants)
            if i % 2:
                order.reverse()
            samples = {name: _time(cases, stream, variants[name], expected) for name in order}
            pairs.append({"order": order, "samples": samples})
        return {
            "schema": "lab.match_dispatch.v1",
            "python_version": platform.python_version(), "system": platform.system(),
            "machine": platform.machine(), "word_acceleration": PortableRngV3._factory is not None,
            "binary_sha256": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest(),
            "stream": stream.model_dump(mode="json"), "cpp_canonical": "off",
            "cases": [[name, best, seed] for name, _, _, best, seed in cases],
            "witness": expected, "pairs": pairs,
        }


if __name__ == "__main__":
    print(json.dumps(trial(), indent=2))
