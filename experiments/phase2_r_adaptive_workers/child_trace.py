"""Child timings are diagnostic only. No wire or persisted payload changes."""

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
    index = int(os.environ["R_WORKER_INDEX"])
    with (home / f"worker-{index}.jsonl").open(
        "x", encoding="utf-8", buffering=1
    ) as log:
        send = connection.send_bytes

        def observed(data):
            if data.startswith(mw._READY):
                log.write(json.dumps({"hello": perf_counter_ns()}) + "\n")
            return send(data)

        connection.send_bytes = observed

        def timer(name, original):
            def measured(*args, **kwargs):
                start = perf_counter_ns()
                if name == "compute_ms":
                    record["received"] = start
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


def summary(home, native, probe):
    from .prepare import require

    timings, waits, hello = [], [], []
    for path in home.glob("worker-*.jsonl"):
        pid = int(path.stem.split("-")[1])
        frames = [json.loads(line) for line in path.read_text().splitlines()]
        if not frames:
            continue
        hello.append((frames[0]["hello"] - probe.launched[pid]) / 1e6)
        for sent, t in zip(probe.requests.get(pid, ()), frames[1:]):
            waits.append((t["received"] - sent) / 1e6)
            timings.append(t)
        require(
            len(frames) - 1 <= len(probe.requests.get(pid, ())), "unrequested response"
        )
    require(all(t["native"] == native for t in timings), "child import mismatch")
    return dict(
        started_trace=len(hello),
        completed_pack=len(timings),
        greeting_ms=hello,
        discarded=len(timings) - probe.accepted,
        queue_and_transfer_ms=sum(waits),
        **{
            k: round(sum(t[k] for t in timings), 4)
            for k in ("compute_ms", "fingerprint_ms", "pack_ms", "bytes")
        },
    )
