"""One short A/B leg, from the lab checkout or its disposable patched twin."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
from unittest.mock import patch

from tools.gen2_perf_lab import match_dispatch as dispatch

from beta_engine.core import numerics_v3
from beta_engine.domain.matches import MatchEngine
from beta_engine.domain.matches import match_engine
from beta_engine.experiment_gen2.native_math import accelerator

ENGINE = "src/beta_engine/domain/matches/match_engine.py"
BLOBS = {"A": "3a87967190f86eebe762775d80d6e25c0b0def39", "B": "9859d6825c2322a78454c140806f96254f43b11a"}


def _checkout(variant):
    root = Path(__file__).resolve().parents[2]

    def git(*args):
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    if (Path(match_engine.__file__).resolve() != root / ENGINE
            or git("rev-parse", "HEAD:src") != "402ed48e8c4df9e4064a12b4a047f6b7631f0032"
            or git("diff", "--name-only", "HEAD", "--", "src", "scripts", "tools") != (
                ENGINE if variant == "B" else "")
            or git("hash-object", ENGINE) != BLOBS[variant]):
        raise RuntimeError("Unexpected checkout, engine or lab changes")
    return git("rev-parse", "HEAD")


def _observe(cases, variant):
    # Instrument the warmup only. Never time the observer, dump checks or cache counters.
    real = MatchEngine._probability_logit
    log = numerics_v3.log
    calls = []
    hits = misses = 0

    def counted(cls, probability):
        nonlocal hits, misses
        before = log.cache_info()
        result = real(probability)
        after = log.cache_info()
        hits += after.hits - before.hits
        misses += after.misses - before.misses
        calls.append(float(probability).hex())
        return result

    with patch.object(MatchEngine, "_probability_logit", classmethod(counted)):
        results = [dispatch.bench.production_match(*case) for case in cases]
    witness = dispatch._witness(results)
    expected = []
    segments = openings = 0
    for result in results:
        for event in result["rally_log"]["events"]:
            trace = event["control_trace"]
            size = len(trace["segments"])
            if size != trace["control_segment_count"]:
                raise RuntimeError("Segment count changed")
            segments += size
            openings += int(size == 0)
            value = float(trace["probability_before_control_player_a"]).hex()
            expected.extend([value] * (2 + size if variant == "A" else 1))
    if calls != expected:
        raise RuntimeError("Logit arguments do not match the ordered rally traces")
    witness.update(segments=segments, openings=openings)
    return witness, {"calls": len(calls), "python_hits": hits, "python_misses": misses}


def trial(leg, native):
    variant = leg[0]
    head = _checkout(variant)
    stream = dispatch.selected_stream(dispatch.VERSION, 803, numerics_v3.VERSION)
    cases = dispatch.bench.match_set()[:6]
    mode = str(int(native))
    with patch.dict(os.environ, SQUASH_GEN2_NATIVE=mode, SQUASH_GEN2_NATIVE_MATCH_RNG=mode,
                    SQUASH_GEN2_CPP_CANONICAL="on" if native else "off"):
        module = dispatch.native_module() if native else None
        if (accelerator(stream, replay=False) is not None) != native:
            raise RuntimeError("Unexpected arithmetic implementation")
        with dispatch.active_match_rng(stream=stream):
            witness, counters = _observe(cases, variant)
        expected = {key: witness[key] for key in ("digest", "logs")}
        dispatch._time(cases, stream, module, expected)  # Warm the restored, uninstrumented method.
        samples = [dispatch._time(cases, stream, module, expected) for _ in range(3)]
    return {
        "schema": "lab.rally.v1", "leg": leg, "engine_blob": BLOBS[variant],
        "environment": {
            "head": head, "python": platform.python_version(), "platform": platform.platform(),
            "native": native, "word_acceleration": dispatch.PortableRngV3._factory is not None,
            "binary": hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest() if native else None,
            "stream": stream.model_dump(mode="json"),
        },
        "witness": witness, "observer": counters, "samples": samples,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("leg", choices=("A1", "B1", "B2", "A2"))
    parser.add_argument("--native", action="store_true")
    args = parser.parse_args()
    print(json.dumps(trial(args.leg, args.native), sort_keys=True))
