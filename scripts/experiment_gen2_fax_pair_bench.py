"""EXPERIMENT — DO NOT MERGE. Two simultaneous reads, no profiler or write commands."""

import argparse
import gc
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def measure(directory, fixture):
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    assert sys.version_info[:3] == (3, 11, 16)
    assert os.getenv("G2_GC_FREEZE") == "0"
    assert (
        Path(sys.modules[L5Runtime.__module__].__file__)
        .resolve()
        .is_relative_to(Path.cwd() / "src")
    )
    clock = []
    barrier = threading.Barrier(
        2,
        action=lambda: clock.append(
            (time.perf_counter(), time.process_time(), resource.getrusage(0).ru_maxrss)
        ),
        timeout=150,
    )

    def reader(index):
        path = directory / str(index)
        store = L5Store(path)
        try:
            barrier.wait()
            start = time.perf_counter()
            cpu = time.thread_time()
            rt = L5Runtime.open(store, "run", "branch")
            try:
                end = time.perf_counter()
                cpu = time.thread_time() - cpu
                barrier.wait()  # Keep both object graphs alive until both have returned.
                assert not rt.pending and len(rt.health.players) == 1040
                assert (
                    rt.head_root,
                    rt.head_id,
                    rt.cp_fp,
                    rt.tour_fingerprint,
                ) == tuple(
                    fixture[k] for k in ("root", "revision", "checkpoint", "tour")
                )
                assert sum(len(getattr(e, "accepted", ())) for e in rt.cp.events) == 86
                assert store.db.total_changes == 0
                hits = getattr(rt, "fax_compared", 0)
                assert hits == (8 if os.getenv("G2_FAX_NATIVE") == "1" else 0)
                return {
                    "thread": threading.get_ident(),
                    "start": start,
                    "end": end,
                    "wall": end - start,
                    "thread_cpu": cpu,
                    "root": rt.head_root,
                    "slots": hits,
                }
            finally:
                rt.close()
        except BaseException:
            barrier.abort()
            raise
        finally:
            store.close()

    before = gc.isenabled(), gc.get_threshold(), gc.get_freeze_count()
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(reader, (0, 1)))
    assert before == (gc.isenabled(), gc.get_threshold(), gc.get_freeze_count())
    assert len({r["thread"] for r in rows}) == 2
    assert max(r["start"] for r in rows) < min(r["end"] for r in rows)
    first, last = clock
    return {
        "readers": rows,
        "wall": last[0] - first[0],
        "cpu": last[1] - first[1],
        "peak_kib": last[2],
        "pid": os.getpid(),
        "python": sys.version.split()[0],
    }


def series(control, candidate, saves, output):
    fixture = json.loads((saves / "fixtures.json").read_text())["before-publish"]
    source = saves / "before-publish.sqlite"
    assert sha(source) == fixture["sha256"]
    with output.open("x", buffering=1) as log:
        for i, arm in enumerate("ABBA", 1):
            folder = (control if arm == "A" else candidate).resolve()
            rev = subprocess.check_output(
                ["git", "rev-parse", "HEAD"], cwd=folder, text=True
            ).strip()
            assert rev == (
                "2035ec678adc26ca5401f1f84fce1ec18f691803"
                if arm == "A"
                else "a743590466534fad32e578a17b09361befd8f7b2"
            )
            subprocess.run(
                ["git", "diff", "--quiet", "HEAD", "--", "src"], cwd=folder, check=True
            )
            env = {k: v for k, v in os.environ.items() if not k.startswith("G2_")}
            env.update(
                PYTHONPATH=os.pathsep.join(
                    str(folder / d) for d in ("src", "scripts", ".")
                ),
                PYTHONHASHSEED="0",
                G2_L5="1",
                G2_INCR="1",
                G2_SHARE="1",
                G2_K27="1",
                G2_FAX_V4="1",
                G2_FAX_W21="1",
                G2_FAX_OPEN="1",
                G2_GC_FREEZE="0",
                BETA_ENGINE_MATCH_WORKERS="0",
                BETA_ENGINE_NEW_RUN_SAVED_STORAGE="saved_v2",
            )
            if arm == "B":
                env.update(G2_FAX_SHARED="1", G2_FAX_NATIVE="1")
            with tempfile.TemporaryDirectory() as work:
                copies = [Path(work) / str(j) for j in (0, 1)]
                for path in copies:
                    shutil.copyfile(source, path)
                    assert sha(path) == fixture["sha256"]
                process = subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--child",
                        work,
                        json.dumps(fixture),
                    ],
                    env=env,
                    cwd=folder,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                row = {
                    "order": i,
                    "arm": arm,
                    "sha": rev,
                    "exit": process.returncode,
                    "input_sha256": fixture["sha256"],
                    "script": sha(Path(__file__)),
                }
                if process.returncode:
                    row["error"] = process.stderr[-2000:]
                else:
                    row.update(json.loads(process.stdout))
                print(json.dumps(row, sort_keys=True), file=log)
                print(i, arm, row.get("wall"), row.get("error", ""), flush=True)
                assert process.returncode == 0 and all(
                    sha(p) == fixture["sha256"] for p in copies
                )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for this diagnostic")
    if sys.argv[1:2] == ["--child"]:
        print(json.dumps(measure(Path(sys.argv[2]), json.loads(sys.argv[3]))))
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        for name in ("control", "candidate", "saves", "output"):
            parser.add_argument(name, type=Path)
        series(**vars(parser.parse_args()))
