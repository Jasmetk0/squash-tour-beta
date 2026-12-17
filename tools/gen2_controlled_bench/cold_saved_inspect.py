"""Profile one native Admin cold GET from an exact, disposable synthetic Save."""

import argparse
import asyncio
import cProfile
import hashlib
import json
import re
import resource
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from pstats import Stats
from tempfile import TemporaryDirectory

ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
SHA256 = re.compile(r"[0-9a-f]{64}")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def exact_checkpoint(source, run, branch, expected_head, expected_root):
    with closing(sqlite3.connect(source.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        owner = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        rows = db.execute("SELECT branch_id,head_revision_id,head_root FROM l5_branches").fetchall()
        drafts = db.execute("SELECT count(*) FROM l5_drafts").fetchone()[0]
        if owner != (run,) or rows != [(branch, expected_head, expected_root)] or drafts:
            raise ValueError("Synthetic copy must own the exact clean Saved position")
        return db.execute("SELECT count(*) FROM l5_revisions").fetchone()[0]


def check_source(path, expected_sha):
    if (path.is_symlink() or not path.is_file() or any(
        sidecar.exists() and sidecar.stat().st_size
        for sidecar in (Path(str(path) + "-wal"), Path(str(path) + "-journal"))
    )):
        raise ValueError("Use a regular, checkpointed synthetic file without an active WAL/journal")
    if digest(path) != expected_sha:
        raise ValueError("Synthetic source SHA-256 does not match")


def stop_measurement(timer, started, source_root):
    wall, cpu = time.perf_counter(), time.process_time()
    if timer is not None:
        timer.disable()
    result = {"wall_s": round(wall - started[0], 6), "cpu_s": round(cpu - started[1], 6)}
    if timer is not None:
        rows = []
        for (file, line, name), (primitive, calls, own, cumulative, _) in Stats(timer).stats.items():
            if not file.startswith(str(source_root) + "/src/"):
                continue
            rows.append({"module": Path(file).relative_to(source_root).as_posix(), "line": line, "function": name,
                         "calls": calls, "primitive": primitive, "own_s": round(own, 6),
                         "cumulative_s": round(cumulative, 6)})
        result["largest_project_cumulative"] = sorted(rows, key=lambda row: -row["cumulative_s"])[:24]
    return result


async def get(app, path):
    sent, received = [], False

    async def receive():
        nonlocal received
        if not received:
            received = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await asyncio.Future()

    async def send(message):
        sent.append(message)

    await app({
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"}, "http_version": "1.1",
        "scheme": "http", "method": "GET", "path": path, "raw_path": path.encode("ascii"),
        "query_string": b"", "headers": [(b"host", b"127.0.0.1")], "root_path": "",
        "client": ("127.0.0.1", 49152), "server": ("127.0.0.1", 80),
    }, receive, send)
    start, = (item for item in sent if item["type"] == "http.response.start")
    return start["status"], b"".join(item.get("body", b"") for item in sent if item["type"] == "http.response.body")


async def observe(copy, run, branch, expected_head, *, profile):
    from beta_engine.api.gen2_admin import create_gen2_admin_app

    source_root = Path(__file__).resolve().parents[2]
    app = create_gen2_admin_app(copy, run, branch)
    path = f"/admin/runs/{run}/branches/{branch}/calendar-tour"
    startup_timer, get_timer = (cProfile.Profile(timer=time.process_time) for _ in range(2)) if profile else (None, None)
    if startup_timer is not None:
        startup_timer.enable()
    started = time.perf_counter(), time.process_time()
    async with app.router.lifespan_context(app):
        startup = stop_measurement(startup_timer, started, source_root)
        if get_timer is not None:
            get_timer.enable()
        started = time.perf_counter(), time.process_time()
        status, body = await get(app, path)
        cold_get = stop_measurement(get_timer, started, source_root)
        if status != 200:
            raise ValueError(f"Native Admin cold read returned {status}")
        value = json.loads(body)
        if (value.get("run_id"), value.get("branch_id"), value.get("saved_head_revision_id"), value.get("saved")) != (
                run, branch, expected_head, True):
            raise ValueError("Native Admin did not read the exact clean Saved position")
        evidence = value["edition_evidence"]
        matches = sum(len(row["matches"]) for row in evidence.values())
        return {"startup": startup, "cold_get": cold_get, "status": status, "matches": matches,
                "completed_seasons": len(value["saved_completed_seasons"]),
                "tour_fingerprint": value["tour_fingerprint"], "checkpoint_fingerprint": value["checkpoint_fingerprint"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", type=Path, required=True, help="Pre-generated synthetic checkpoint, never a private Run")
    parser.add_argument("--sha256", required=True, help="Physical SHA-256 of the checkpointed input")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--branch-id", required=True)
    parser.add_argument("--saved-head", required=True)
    parser.add_argument("--saved-root", required=True)
    parser.add_argument("--profile", action="store_true", help="Heavily instrumented timing; don't compare with the plain run")
    args = parser.parse_args()
    if (any(not ID.fullmatch(key) for key in (args.run_id, args.branch_id, args.saved_head))
            or not SHA256.fullmatch(args.sha256) or not SHA256.fullmatch(args.saved_root)):
        parser.error("Provide exact Saved identifiers and physical digests")
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    check_source(args.synthetic, args.sha256)
    source = args.synthetic.resolve(strict=True)
    with TemporaryDirectory(prefix="gen2-cold-synthetic-") as work:
        copy = Path(work) / "cold.sqlite"
        shutil.copyfile(source, copy)
        if digest(copy) != args.sha256:
            raise ValueError("The exact synthetic copy changed")
        revisions = exact_checkpoint(copy, args.run_id, args.branch_id, args.saved_head, args.saved_root)
        report = asyncio.run(observe(copy, args.run_id, args.branch_id, args.saved_head, profile=args.profile))
        check_source(copy, args.sha256)
        check_source(source, args.sha256)
    print(json.dumps({"mode": "profiled" if args.profile else "plain", "database_bytes": source.stat().st_size,
                      "checked_sha256": args.sha256, "saved_head": args.saved_head, "saved_root": args.saved_root,
                      "revisions": revisions, "peak_parent_rss_linux_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      **report}, indent=2))


if __name__ == "__main__":
    main()
