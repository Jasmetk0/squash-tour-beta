"""Measure the opt-in canonical writer around real loopback Execute, Save and reads.

Creates its own generated career; never accepts a user database. The harness pins
the post-copy Save ID so the complete signed history can be compared bytewise.
"""

import argparse
import json
import os
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
from contextlib import closing, contextmanager
from hashlib import file_digest, sha256
from itertools import count
from pathlib import Path
from uuid import UUID

from tests.api.test_saved_revision_history_api import _free_port
from tests.support.gen2_http import call, save_request
from tests.support.gen2_native import NativeCareer, NativeTour
from tests.support.gen2_native_qmain import PaddedPairCase, same_sporting_state
from tests.support.gen2_reviewed_campaign import advance_to


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def payload_digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def child(path, port, run_id, branch_id, metrics, mode):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    os.environ["SQUASH_GEN2_CPP_CANONICAL"] = mode
    configure_internal_runtime()
    if mode != "off":
        from beta_engine.experiment_gen2.native_encoding import _load

        _load()  # No silent fallback when this is meant to measure native.
    import uvicorn

    from beta_engine.api import gen2_admin

    ids = count(1 << 120)
    gen2_admin.uuid4 = lambda: UUID(int=next(ids))
    app = gen2_admin.create_gen2_admin_app(path, run_id, branch_id)
    with metrics.open("x", encoding="utf-8", buffering=1) as output:
        async def measured(scope, receive, send):
            operation = scope.get("path", "").rsplit("/", 1)[-1]
            if scope.get("method") == "GET" and operation == "calendar-tour":
                operation = "inspect"
            elif scope.get("method") != "POST" or operation not in {"execute", "save"}:
                await app(scope, receive, send)
                return
            stats = app.state.gen2.store.serial_encoding_stats
            before = dict(stats)
            wall, cpu = time.perf_counter(), time.process_time()
            await app(scope, receive, send)
            output.write(json.dumps({
                "operation": operation, "wall": time.perf_counter() - wall,
                "cpu": time.process_time() - cpu,
                "rss_kib_process_peak": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "writer": {key: value - before.get(key, 0) for key, value in stats.items()},
            }) + "\n")

        uvicorn.run(measured, host="127.0.0.1", port=port, workers=1, proxy_headers=False, access_log=False)


@contextmanager
def serve(career, folder, mode, *, cold=False):
    port = _free_port()
    label = mode + "-cold" if cold else mode
    base = f"http://127.0.0.1:{port}"
    with (folder / f"server-{label}.log").open("x", encoding="utf-8") as log:
        proc = subprocess.Popen(
            [sys.executable, "-m", "tools.gen2_controlled_bench.canonical_http_abba", "--child",
             str(career.database), str(port), career.run, career.source, str(folder / f"{label}.jsonl"), mode],
            stdout=log, stderr=log,
        )
        try:
            until = time.monotonic() + 40
            while proc.poll() is None and time.monotonic() < until:
                try:
                    call("GET", base + "/health", 200)
                except OSError:
                    time.sleep(.1)
                else:
                    break
            else:
                raise RuntimeError(f"Native HTTP startup failed with exit {proc.poll()}")
            yield NativeTour(base + career.route(), proc)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)


def prepare(folder, population):
    case = PaddedPairCase("synthetic-writer-abba", population=population)
    career = case.create(folder)
    with career.serve() as tour:
        advance_to(tour, 0, 2)
        case.approve(tour)
        advance_to(tour, 0, 4)
    return career


def run_trial(folder, original, mode):
    folder.mkdir()
    path = folder / "career.sqlite"
    shutil.copyfile(original.database, path)
    source_sha = digest(original.database)
    assert digest(path) == source_sha
    career = NativeCareer(path, original.opening)
    proofs, wall = [], []
    with serve(career, folder, mode) as tour:
        for i in range(1, 7):
            reviewed = tour.review("next-slot", f"writer-trial-slot-{i}")
            started = time.perf_counter()
            result = tour.execute(reviewed)
            wall.append(["execute", time.perf_counter() - started])
            view = tour.view()
            started = time.perf_counter()
            receipt = call("POST", tour.url + "/save", 201, save_request(view))
            wall.append(["save", time.perf_counter() - started])
            proofs.append([payload_digest(result), payload_digest(receipt)])
        final = tour.view()
    with serve(career, folder, mode, cold=True) as tour:
        started = time.perf_counter()
        cold = tour.view()
        wall.append(["cold_inspect", time.perf_counter() - started])
    same_sporting_state(cold, final)
    assert final["saved_head_revision_id"] == cold["saved_head_revision_id"]
    assert sum(len(row["matches"]) for row in cold["edition_evidence"].values()) == 40
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    native = [json.loads(row) for row in (folder / f"{mode}.jsonl").read_text().splitlines()]
    native = [row for row in native if row["operation"] != "inspect"]
    cold_measure, = (json.loads(row) for row in (folder / f"{mode}-cold.jsonl").read_text().splitlines())
    assert len(native) == 12
    if mode != "off":
        assert sum(row["writer"].get("calls", 0) for row in native) > 0
    stable = {key: cold[key] for key in ("state", "checkpoint_fingerprint", "tour_fingerprint", "players",
                                        "edition_evidence", "contributions", "saved_head_revision_id")}
    return {"mode": mode, "wall_http": wall, "server": native, "cold": cold_measure, "proof": proofs,
            "source_sha": source_sha, "sqlite_sha": digest(path), "view_sha": payload_digest(stable),
            "sqlite_bytes": path.stat().st_size, "matches": 40}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--population", type=int, default=128, choices=(128, 256, 512))
    parser.add_argument("--order", default="ABBA", choices=("AB", "ABBA", "ABV"))
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir()
    seed = output / "initial"
    seed.mkdir()
    career = prepare(seed, args.population)
    before = digest(career.database)
    assert not career.database.with_name("career.sqlite-wal").exists()
    rows = []
    for i, arm in enumerate(args.order):
        row = run_trial(output / f"arm-{i}-{arm}", career, {"A": "off", "B": "on", "V": "verify"}[arm])
        if rows:
            for field in ("proof", "source_sha", "sqlite_sha", "view_sha", "matches"):
                assert rows[0][field] == row[field], field
        rows.append(row)
        (output / "evidence.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    assert before == digest(career.database)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        path, port, run, branch, metrics, mode = sys.argv[2:]
        child(Path(path), int(port), run, branch, Path(metrics), mode)
    else:
        main()
