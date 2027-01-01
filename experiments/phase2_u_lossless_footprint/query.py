"""Known-slot query and independent compressor timings. Does not use a Saved API cache."""

import json
import os
import subprocess
import sys
import zlib
from contextlib import closing
from pathlib import Path

import bench
import capsule as c
import variants


def details(raw, count):
    from beta_engine.experiment_gen2 import history_lookup, runtime_l5

    with history_lookup._own_memos():
        event = history_lookup.decode_checkpoint_event(raw, runtime_l5._event_model)
        c.check(len(event.accepted) >= count, "batch size")
        return [m.model_dump_json().encode() for m in event.accepted[:count]]


def run(source, path, mode, key):
    with closing(c.connect(source)) as db:
        raw = bench.read_stock(db, key)
        original = c.body(db, "l5_blobs", key)
    wanted = details(raw, 4)
    with closing(c.connect(path)) as db:
        stock = mode == "stock"
        if not stock:
            c.check(c.info(db) == mode, "mode")

        def fetch(n):
            return details(
                bench.read_stock(db, key) if stock else c.read(db, key, mode), n
            )

        first, one = bench.measure(lambda: fetch(1))
        batch, many = bench.measure(lambda: fetch(4))
        c.check(first == wanted[:1] and batch == wanted, "detail parity")
        frame, encode = bench.measure(
            lambda: zlib.compress(raw, 6) if stock else variants.encode(mode, raw)
        )
        c.check(
            frame == original if stock else b"U" + frame == c.body(db, "u_bodies", key),
            "codec identity",
        )
    return {
        "arm": mode,
        "one": one,
        "four": many,
        "encode": encode,
        "slot_bytes": len(raw),
        "frame_bytes": len(frame),
    }


def series(source, directory, proof):
    c.check(c.validate(source) == proof["source_sha256"], "fixture identity")
    with closing(c.connect(source)) as db:
        key = bench.select_slots(db)[0]
    results = {}
    for mode in (
        ("wide",) if proof.get("schema") == "u.advanced.v1" else ("columns", "token")
    ):
        archive = directory / (mode + ".ulab")
        record = next(r for r in proof["controls"] if r["mode"] == mode)
        c.check(c.checksum(archive) == record["sha256"], "archive identity")
        runs = []
        for arm in "AAABBABAAB":
            path, selected = (source, "stock") if arm == "A" else (archive, mode)
            out = subprocess.check_output(
                [sys.executable, __file__, "worker", source, path, selected, key]
            )
            runs.append(json.loads(out))
        results[mode] = {
            "runs": runs,
            "summary": {
                label: {
                    op: bench.stats([r[op]["wall_ms"] for r in subset])
                    for op in ("one", "four", "encode")
                }
                for label, subset in (
                    ("AA", runs[:2]),
                    ("A", [r for r in runs[2:] if r["arm"] == "stock"]),
                    ("B", [r for r in runs[2:] if r["arm"] == mode]),
                )
            },
        }
    return {
        "schema": "u.query.v1",
        "source_sha256": proof["source_sha256"],
        "native": bool(os.getenv("U_NATIVE")),
        "encoder": bool(os.getenv("U_ENCODER")),
        "modes": results,
    }


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        output = run(Path(sys.argv[2]), Path(sys.argv[3]), *sys.argv[4:])
    else:
        output = series(
            Path(sys.argv[1]),
            Path(sys.argv[2]),
            json.loads(Path(sys.argv[3]).read_text()),
        )
    print(json.dumps(output, indent=2))
