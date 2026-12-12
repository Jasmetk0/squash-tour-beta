"""One-shot diagnostic around the pinned profiler. Do not trigger or change collection."""
import gc
import json
import runpy
import time
from hashlib import sha256
from pathlib import Path


def main():
    intervals = []

    def observe(phase, info):
        if info["generation"] != 2:
            return
        now = time.perf_counter()
        if phase == "start":
            intervals.append({"start": now})
        else:
            intervals[-1].update(end=now, collected=info["collected"], uncollectable=info["uncollectable"])

    threshold = gc.get_threshold()
    assert gc.isenabled()
    gc.callbacks.append(observe)
    try:
        runpy.run_module("experiment_gen2_restart_profile", run_name="__main__")
    finally:
        gc.callbacks.remove(observe)
    assert gc.isenabled() and gc.get_threshold() == threshold
    print(json.dumps({"op": "gc2", "threshold": threshold, "intervals": intervals,
                      "observer_sha": sha256(Path(__file__).read_bytes()).hexdigest()}, separators=(",", ":")))


if __name__ == "__main__":
    main()
