"""Profile-only child boot shim. The stock private wire and checksum are unchanged."""

import json
import os
from pathlib import Path
from time import perf_counter_ns


def serve(connection):
    from beta_engine.experiment_gen2 import match_workers as mw
    from beta_engine.experiment_gen2.match_rng import configured_match_rng
    from .prepare import sha, require

    home = Path(os.environ["R_TRACE"])
    record = dict(native=None)
    if os.environ.get("SQUASH_GEN2_NATIVE") == "1":
        from beta_engine.experiment_gen2.native_module import native_module

        module = native_module()
        require(configured_match_rng() is module.match_rng, "worker RNG fallback")
        record["native"] = sha(Path(module.__file__))
    with (home / f"worker-{os.getpid()}.jsonl").open(
        "x", encoding="utf-8", buffering=1
    ) as log:

        def timer(name, original):
            def measured(*args, **kwargs):
                start = perf_counter_ns()
                result = original(*args, **kwargs)
                record[name] = (perf_counter_ns() - start) / 1e6
                if name == "pack_ms":
                    record["bytes"] = len(result)
                    log.write(json.dumps(record) + "\n")
                return result

            return measured

        mw._play = timer("compute_ms", mw._play)
        mw._result_fingerprint = timer("fingerprint_ms", mw._result_fingerprint)
        mw._packed = timer("pack_ms", mw._packed)
        mw._serve(connection)


def summary(home, native):
    files = sorted(home.glob("worker-*.jsonl"))
    timings = [
        json.loads(line) for path in files for line in path.read_text().splitlines()
    ]
    from .prepare import require

    require(all(t["native"] == native for t in timings), "child import mismatch")
    return dict(
        started_trace=len(files),
        completed_pack=len(timings),
        **{
            k: round(sum(t[k] for t in timings), 4)
            for k in ("compute_ms", "fingerprint_ms", "pack_ms", "bytes")
        },
    )
