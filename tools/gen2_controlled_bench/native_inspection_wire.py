"""Pair the exact Gen II inspection wire with/without default DTO encoding."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from statistics import median
from types import SimpleNamespace
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ARMS = ("baseline", "direct", "direct", "baseline") * 2
WARM_REQUESTS = 12
MODULE = "tools.gen2_controlled_bench.native_inspection_wire"


def _child(database, port, run_id, branch_id, mode):
    if (database.name != "synthetic.sqlite" or database.is_symlink()
            or not database.parent.name.startswith("gen2-native-wire-arm-")):
        raise ValueError("Only the generated disposable benchmark clone may be served")
    if mode not in ARMS:
        raise ValueError("Unknown local comparison arm")
    os.environ.update(SQUASH_ENGINE_MODE="gen2", SQUASH_GEN2_DATABASE=str(database),
                      SQUASH_GEN2_RUN_ID=run_id, SQUASH_GEN2_BRANCH_ID=branch_id,
                      SQUASH_GEN2_MAX_READERS="1")
    import uvicorn

    from beta_engine.api import gen2_admin
    from beta_engine.main import app

    if mode == "baseline":
        # Ordinary FastAPI used this return value before the transport-only
        # shortcut. Leave every validation, view and middleware unchanged.
        gen2_admin._inspection_response = lambda view: view
    uvicorn.run(app, host="127.0.0.1", port=port, proxy_headers=False,
                access_log=False, workers=1, log_level="warning")


def _read(opener, base, url):
    with opener.open(base + url, timeout=120) as response:
        body = response.read()
        headers = (response.status, response.headers["Content-Type"], response.headers["Content-Length"])
        if headers != (200, "application/json", str(len(body))):
            raise AssertionError(f"Unexpected inspection wire: {headers}")
        return body, headers


def _trial(path, identity, owner, route, mode):
    from tests.api.test_saved_revision_history_api import _free_port
    from tools.gen2_controlled_bench.native_read_accounting import delta_io, read_io
    from tools.gen2_controlled_bench.native_scale import ROOT, TICKS, peak_rss, require
    from tools.gen2_controlled_bench.native_worker_abba import (
        digest_file,
        proc_ticks,
        sampling,
    )

    with tempfile.TemporaryDirectory(prefix="gen2-native-wire-arm-") as temporary:
        clone = Path(temporary) / "synthetic.sqlite"
        shutil.copyfile(path, clone)
        require(digest_file(clone) == identity, "Arm did not start from the exact audited SQLite bytes")
        port = _free_port()
        base = f"http://127.0.0.1:{port}"
        env = {k: v for k, v in os.environ.items() if not k.startswith(("G2_", "SQUASH_"))}
        env.update(PYTHONHASHSEED="0", PYTHONPATH=os.pathsep.join(map(str, (ROOT / "src", ROOT))))
        command = [sys.executable, "-m", MODULE, "--compare-child", str(clone), str(port),
                   owner[1], owner[3], mode]
        start = time.perf_counter()
        child = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True)
        try:
            opener = build_opener(ProxyHandler({}))
            while child.poll() is None and time.perf_counter() - start < 90:
                try:
                    _read(opener, base, "/health")
                    break
                except URLError:
                    time.sleep(.05)
            else:
                raise RuntimeError(f"Managed inspection measurement server failed: {child.poll()}")
            ready = time.perf_counter() - start
            before = proc_ticks(child.pid)
            io_before = read_io(child.pid)
            timings, digests = [], []
            with sampling(child.pid) as observations:
                for _ in range(1 + WARM_REQUESTS):
                    t0 = time.perf_counter()
                    body, headers = _read(opener, base, route)
                    timings.append(time.perf_counter() - t0)
                    digests.append(hashlib.sha256(body).hexdigest())
            after = proc_ticks(child.pid)
            io_after = read_io(child.pid)
            memory = [row for row in observations if row is not None]
            require(len(set(digests)) == 1, "Cold and warm HTTP bytes differed")
            result = {
                "mode": mode, "ready_s": ready, "cold_s": timings[0], "warm_s": timings[1:],
                "cpu_main_s": (after[0] - before[0]) / TICKS,
                "cpu_waited_children_s": (after[1] - before[1]) / TICKS,
                "hwm_main_kib": peak_rss(child.pid),
                "sampled_group_peak_kib": max((row[1] for row in memory), default=None),
                "sampled_group_children": max((row[2] for row in memory), default=None),
                "io": delta_io(io_before, io_after), "wire_sha256": digests[0],
                "status": headers[0], "content_type": headers[1], "http_body_bytes": headers[2],
            }
        finally:
            child.terminate()
            try:
                child.wait(10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        require(digest_file(clone) == identity, "Read-only projection changed the fixture SQLite file")
        return result, json.loads(body)


def summarize(arms):
    return {
        mode: {
            "median_cold_s": median(arm["cold_s"] for arm in selected),
            "median_warm_s": median(elapsed for arm in selected for elapsed in arm["warm_s"]),
            "warm_arm_medians_s": [median(arm["warm_s"]) for arm in selected],
            "median_total_server_cpu_s": median(
                arm["cpu_main_s"] + arm["cpu_waited_children_s"] for arm in selected
            ),
            "median_main_hwm_kib": median(arm["hwm_main_kib"] for arm in selected),
        }
        for mode in sorted(set(ARMS))
        if (selected := [arm for arm in arms if arm["mode"] == mode])
    }


def measure(path, opening, owner, route, expected):
    from tools.gen2_controlled_bench.native_scale import (
        Measurement,
        require,
        stored_rows,
    )
    from tools.gen2_controlled_bench.native_worker_abba import digest_file

    identity = digest_file(path)
    audit = Measurement(path).cli("audit_fixture", "audit", path, *owner)
    rows = stored_rows(path)
    require(audit == {"started_at": opening["revision_id"], "head": expected["saved_head_revision_id"],
                          "anchor": "not-used", "steps": 11, "revisions": rows["revisions"] - 1},
            "The generated fixture did not reproduce its whole Saved career")
    require(digest_file(path) == identity, "Source audit modified the saved file")
    arms = []
    for mode in ARMS:
        row, json_view = _trial(path, identity, owner, route, mode)
        require(json_view == {**expected, "draft_version": 0}, "Arm did not reproduce authoritative inspection")
        print(mode, round(row["cold_s"], 4), round(median(row["warm_s"]), 4), file=sys.stderr, flush=True)
        arms.append(row)
    require(len({arm["wire_sha256"] for arm in arms}) == 1, "Arms changed exact HTTP body bytes")
    require(digest_file(path) == identity, "Source fixture bytes changed across comparison")
    return {"schema": "gen2.native-inspection-wire.v1", "saved_db_sha256": identity,
                "saved_db_bytes": path.stat().st_size, "scope": {"players": len(expected["players"]), "width": 52,
                    "week": 4, "matches": sum(len(e["matches"]) for e in expected["edition_evidence"].values())},
                "saved_replay": audit, "warm_requests_per_arm": WARM_REQUESTS, "source_commit": git("rev-parse", "HEAD"),
                "environment": {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                                 "cpu_affinity": len(os.sched_getaffinity(0))},
                "summary": summarize(arms), "arms": arms}


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(64, 1000), default=1000)
    parser.add_argument("--compare-child", nargs=5, metavar=("DATABASE", "PORT", "RUN", "BRANCH", "MODE"),
                        help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.compare_child:
        database, port, run_id, branch_id, mode = args.compare_child
        return _child(Path(database), int(port), run_id, branch_id, mode)
    if sys.platform != "linux" or not __debug__:
        parser.error("The resource instrumentation requires Linux /proc and a non-optimized interpreter")
    from tools.gen2_controlled_bench.native_scale import Measurement, prepare_saved

    with tempfile.TemporaryDirectory(prefix="gen2-native-wire-source-") as temporary:
        directory = Path(temporary)
        path = directory / "synthetic.sqlite"
        generated = SimpleNamespace(players=args.players, draw=8, width=52, seasons=2, seed=802, weeks_after=0)
        opening, owner, route, *_, expected = prepare_saved(generated, directory, Measurement(path))
        report = measure(path, opening, owner, route, expected)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
