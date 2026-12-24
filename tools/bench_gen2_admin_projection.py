"""One fresh process and one private generated SQLite copy per Admin measurement."""

from __future__ import annotations

import argparse
import asyncio
import gc
import hashlib
import json
import pstats
import random
import shutil
import sqlite3
import sys
import tempfile
import time
from collections import Counter
from contextlib import asynccontextmanager, closing, contextmanager
from http.client import HTTPConnection
from pathlib import Path
from unittest.mock import patch
from uuid import UUID


@contextmanager
def _collections(row):
    """Observe automatic pauses without cProfile, SQL callbacks or their allocations."""
    starts = {}
    row["gc_seconds"] = [0.0] * 3
    row["collections"] = [0] * 3

    def observe(phase, info):
        generation = info["generation"]
        if phase == "start":
            starts[generation] = time.perf_counter()
        elif generation in starts:
            row["gc_seconds"][generation] += time.perf_counter() - starts.pop(
                generation
            )
            row["collections"][generation] += 1

    gc.callbacks.append(observe)
    try:
        yield
    finally:
        gc.callbacks.remove(observe)


def _profile(profile):
    selected = {
        "_load_head",
        "audit_history",
        "advance_native_health_week",
        "verify_live_sources",
        "authenticated_lineage",
        "restore",
        "_decode",
        "_decode_list",
        "_parse_lifecycle_json",
        "_parse_health_json",
        "_decode_tour",
        "_ctx",
        "get_lifecycle",
        "load_saved_initial_world",
        "completed_season_indices",
        "public_inspection",
        "append_contributions",
        "canonical_award_result",
        "slot_inspection",
        "_saved_directory",
        "_closed_indices",
        "group_match_digest",
        "group_tournament_digest",
        "_week_allocations",
        "read_header",
        "validate_origin",
        "check_head",
        "validate_evidence",
        "_decode_cp",
        "_consistent_inspection",
        "_inspection_from_context",
        "inspection",
        "_inspection_response",
        "attach",
        "_refresh",
        "_combine",
        "_scan",
        "_scan_cross_week",
        "_decode_event",
        "_week",
        "project_edition",
        "completed_tournaments",
        "completed_group_result",
        "group_standings",
        "edition_results",
        "match_digest",
        "_snapshot",
        "tournament_digest",
        "canonical_sha256",
        "canonical_hash",
        "model_dump",
        "model_validate_json",
        "fingerprint",
        "_inflate_bytes",
        "project",
        "_read_pair",
        "_read_states",
        "ranking_at",
        "counted_sources",
        "_directory",
        "validate_event",
        "exact_catalog",
        "history_at",
        "global_replay_projection_scope",
    }
    stats = pstats.Stats(profile).stats
    top = set(sorted(stats, key=lambda k: -stats[k][2])[:12])
    rows = {}
    for key, (_, count, own, total, _) in stats.items():
        path, line, name = key
        if (
            key in top
            or name in selected
            or "_hashlib." in name
            or "_g2_canonical." in name
        ):
            name = name.split(" at 0x")[0]
            rows[f"{Path(path).name}:{line}:{name}"] = [
                count,
                round(own, 6),
                round(total, 6),
            ]
    return rows


def _wire(port, path, payload):
    with closing(HTTPConnection("127.0.0.1", port, timeout=120)) as conn:
        body = None if payload is None else json.dumps(payload).encode()
        conn.request(
            "GET" if body is None else "POST",
            path,
            body,
            {"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        return response.status, response.read()


@contextmanager
def _workspace(retain):
    if retain is None:
        with tempfile.TemporaryDirectory() as tmp:
            yield Path(tmp)
    else:
        # Keep a timed-out copy for offline inspection, never open an old one.
        retain.mkdir(exist_ok=False)
        yield retain.resolve()


def _durable_position(db, branch):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as reader:
        reader.execute("BEGIN")
        pointer = reader.execute(
            "SELECT head_revision_id, head_root FROM l5_branches WHERE branch_id=?",
            (branch,),
        ).fetchone()
        drafts = reader.execute(
            "SELECT COUNT(*) FROM l5_drafts WHERE branch_id=?", (branch,)
        ).fetchone()[0]
        return {"pointer": pointer, "drafts": drafts}


async def run(args, db, cpu, wall):
    import uvicorn

    from tools import bench_gen2_recovery as recovery

    recovery.bench.configure_benchmark_runtime()
    from beta_engine.api import gen2_admin
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import native_entry_portfolio
    from tests.support.gen2_http import save_request

    samples = {
        "imports": {
            "wall": time.perf_counter() - wall,
            "cpu": time.process_time() - cpu,
        }
    }
    source = args.source.resolve(strict=True)
    if any(Path(str(source) + s).exists() for s in ("-wal", "-shm", "-journal")):
        raise ValueError("Close the generated snapshot first")
    copy_started = time.perf_counter()
    digest = recovery._digest(source)
    shutil.copyfile(source, db)
    if recovery._digest(db) != digest:
        raise ValueError("Copy differs")
    copy_wall = time.perf_counter() - copy_started
    with closing(sqlite3.connect(db)) as conn:
        [(branch, head, root)] = conn.execute(
            "SELECT branch_id,head_revision_id,head_root FROM l5_branches"
        )
        run_id = conn.execute(
            "SELECT value FROM l5_meta WHERE key='run_id'"
        ).fetchone()[0]
    prefix = f"/admin/runs/{run_id}/branches/{branch}/calendar-tour"
    identities = {
        "input": digest,
        "size": source.stat().st_size,
        "run": run_id,
        "branch": branch,
        "responses": {},
    }
    counts = Counter()
    active = None
    port = None

    def counters():
        if active is None:
            return Counter()
        return Counter(active.store.counters.as_dict()) + Counter(
            active.store.serial_encoding_stats
        )

    @contextmanager
    def measure(name):
        row = samples[name] = {"start_kib": recovery._rss()}
        before = counters()
        with (
            _collections(row)
            if args.mode == "gc"
            else recovery._diagnostics(args.mode, row, counts)
        ):
            cpu, wall = time.process_time(), time.perf_counter()
            yield
            row.update(wall=time.perf_counter() - wall, cpu=time.process_time() - cpu)
        row.update(
            rss_kib=recovery._rss(),
            peak_kib=recovery.peak_rss_kib(),
            counters=counters() - before,
            db_bytes=db.stat().st_size,
            wal_bytes=wal.stat().st_size if (wal := Path(str(db) + "-wal")).exists() else 0,
        )

    @asynccontextmanager
    async def serve(name):
        nonlocal active, port
        with measure(name):
            app = gen2_admin.create_gen2_admin_app(db, run_id, branch)
            server = uvicorn.Server(
                uvicorn.Config(
                    app,
                    host="127.0.0.1",
                    port=0,
                    log_level="error",
                    proxy_headers=False,
                    access_log=False,
                    ws="none",
                )
            )
            task = asyncio.create_task(server.serve())
            while not server.started:
                if task.done():
                    await task
                    raise RuntimeError("Server startup failed")
                await asyncio.sleep(0.001)
            active = app.state.gen2
            port = server.servers[0].sockets[0].getsockname()[1]
        try:
            if active.pending or (
                active._native_writer is None and not args.allow_python
            ):
                raise ValueError("Expected clean native runtime")
            yield
        finally:
            server.should_exit = True
            await task
            active = None
            port = None

    async def request(name, suffix="", payload=None, status=200):
        def position():
            return (
                active.store.db.total_changes,
                active.store.db.in_transaction,
                active.draft_version,
                active.head_id,
                active.head_root,
                active.tour_fingerprint,
                len(active.pending),
                len(active.sink.pending),
                random.getstate(),
            )

        before = position()
        started = time.perf_counter()
        try:
            with measure(name):
                code, raw = await asyncio.to_thread(_wire, port, prefix + suffix, payload)
        except TimeoutError:
            # Even a timed-out POST may have committed. Observe the actual
            # pointer and journal on a separate reader. Never retry a write.
            failure = report["timeout"] = {
                "phase": name,
                "elapsed": time.perf_counter() - started,
                "before": before[3:5],
                "runtime": (active.head_id, active.head_root),
            }
            try:
                failure.update(_durable_position(db, branch))
                if name == "restore":
                    code, body = await asyncio.to_thread(_wire, port, prefix + "/saved-revisions", None)
                    failure["history"] = [code, len(body), hashlib.sha256(body).hexdigest()]
            except (OSError, sqlite3.Error) as error:
                failure["observation_error"] = type(error).__name__
            finally:
                print(json.dumps(report, sort_keys=True), flush=True)
            raise
        if code != status:
            raise RuntimeError(f"{name} returned HTTP {code}")
        if (
            payload is None or name == "preview" or status == 409
        ) and position() != before:
            raise ValueError(f"{name} changed the read position")
        value = json.loads(raw)
        identities["responses"][name] = [
            code,
            len(raw),
            hashlib.sha256(raw).hexdigest(),
            canonical_hash(value),
        ]
        return value

    async def preview_next(due):
        cmd = {
            "command_id": due["command_id"] if due else "admin-projection",
            "action": "resolve-live-entry" if due else "transition",
            "edition_id": None,
            "expected_saved_head": head,
            "expected_checkpoint_fingerprint": first["checkpoint_fingerprint"],
            "expected_tour_fingerprint": first["tour_fingerprint"],
            "seed": 231,
            "operator_label": "Admin",
            "audit_reason": "Review actual native Tour operation",
            "data": due["data"] if due else {},
        }
        identities["action"] = cmd["action"]
        return cmd, await request("preview", "/preview", cmd)

    def snapshot():
        return [
            active.head_id,
            active.head_root,
            active.cp_fp,
            active.tour_fingerprint,
            canonical_hash(active.header["components"]),
            canonical_hash(active.summary["facts"]),
            canonical_hash(active.ancestors()),
        ]

    report = {
        "mode": args.mode,
        "copy_and_hash_wall": copy_wall,
        "identity": identities,
        "samples": samples,
        "direct_preview": args.direct_preview,
    }
    await asyncio.to_thread(lambda: None)

    async def restore(original, target, bound, *, new_revisions):
        path = "/saved-revisions/" + target
        review = await request("review", path + "/restore-preflight")
        if review["review"]["expected_target_root"] != bound:
            raise ValueError("Unexpected Restore target")
        await request(
            "restore",
            path + "/restore",
            {**review["review"], "explicit_confirmation": True},
            201,
        )
        restored = await request("restored")
        if (
            restored != await request("restored_repeat")
            or active.ancestors()[new_revisions:] != original
        ):
            raise ValueError("Restore drift")
        header = active.store.read_header(run_id, target, bound)
        if any(
            header[k] != active.header[k]
            for k in (
                "summary",
                "components",
                "tour_fingerprint",
                "checkpoint_fingerprint",
            )
        ):
            raise ValueError("Restored wrong components")
        identities["restored"] = snapshot()

    def finish():
        if recovery._digest(source) != digest:
            raise ValueError("Original changed")
        report["disk_bytes"] = db.stat().st_size
        if sys.platform == "win32":
            return report
        import resource

        children = resource.getrusage(resource.RUSAGE_CHILDREN)
        if children.ru_maxrss:
            # Linux reports the largest child, not a simultaneous process-tree peak.
            report["children"] = {
                "cpu": children.ru_utime + children.ru_stime,
                "largest_peak_kib": children.ru_maxrss,
            }
        return report

    if args.restore_only:
        # Measure an expensive target in isolation without another
        # sporting command, Save or cold projection of the source.
        async with serve("open"):
            if (active.head_id, active.head_root) != (head, root):
                raise ValueError("Wrong head")
            original = active.ancestors()
            target, bound = original[args.age]
            report["restore_only"] = True
            identities.update(source=snapshot(), target=[target, bound])
            await restore(original, target, bound, new_revisions=1)
        return finish()

    async with serve("open"):
        if (active.head_id, active.head_root) != (head, root):
            raise ValueError("Wrong head")
        first = await request("first")
        # In the control series the very next request comes straight from
        # the wire view, before any repeat GET, lineage or portfolio lookup.
        if args.direct_preview:
            cmd, preview = await preview_next(first.get("pending_auto_entry"))
        if first != await request("repeat") or not first["saved"]:
            raise ValueError("Unstable first response")
        identities.update(
            source=snapshot(),
            players=len(active.world.players),
            ordinal=active.state.week.ordinal,
            events=active.closed["cp.events"].base,
            editions=len(first["edition_evidence"]),
            matches=sum(len(e["matches"]) for e in first["edition_evidence"].values()),
        )
        if not args.read_only:
            original = active.ancestors()
            target, bound = original[args.age]
            identities["target"] = [target, bound]
            if not args.direct_preview:
                cmd, preview = await preview_next(
                    native_entry_portfolio.pending(active)
                )
            execution = await request(
                "execute",
                "/execute?include_inspection=true",
                {
                    "command": cmd,
                    "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True,
                },
                201,
            )
            draft = await request("draft")
            if draft["saved"] or draft != execution["inspection"]:
                raise ValueError("Invalid working draft")
            saved = await request("save", "/save", save_request(draft), 201)
            await request(
                "stale",
                "/save",
                {
                    **save_request(draft),
                    "expected_calendar_tour_fingerprint": first["tour_fingerprint"],
                },
                409,
            )
            after = await request("saved")
            if (
                not after["saved"]
                or after["saved_head_revision_id"]
                != saved["saved_revision"]["revision_id"]
            ):
                raise ValueError("Wrong Saved response")
            identities["saved"] = snapshot()
            await request("history", "/saved-revisions")
            del first, execution, draft, preview
    gc.collect()
    if not args.read_only and not args.through_save:
        async with serve("restart"):
            reopened = await request("reopened")
            if identities["saved"] != snapshot() or reopened != {
                **after,
                "draft_version": reopened["draft_version"],
            }:
                raise ValueError("Physical restart changed the Saved projection")
            await restore(original, target, bound, new_revisions=2)
    return finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--retain", type=Path, help="New private directory for this one disposable copy")
    parser.add_argument("--age", type=int, default=9)
    parser.add_argument(
        "--launch-clock",
        type=float,
        help="Parent time.perf_counter() just before starting this process",
    )
    scope = parser.add_mutually_exclusive_group()
    scope.add_argument("--read-only", action="store_true")
    scope.add_argument(
        "--restore-only",
        action="store_true",
        help="Review and Restore directly from the clean opened copy, then read twice",
    )
    scope.add_argument(
        "--through-save",
        action="store_true",
        help="Stop after Saved history, before restart",
    )
    parser.add_argument(
        "--direct-preview",
        action="store_true",
        help="Preview immediately after the first GET",
    )
    parser.add_argument("--allow-python", action="store_true")
    parser.add_argument(
        "--mode", choices=("time", "profile", "alloc", "gc"), default="time"
    )
    args = parser.parse_args()
    if args.direct_preview and (args.read_only or args.restore_only):
        parser.error("--direct-preview requires commands")
    with _workspace(args.retain) as tmp:
        cpu, wall = time.process_time(), time.perf_counter()
        from tools import bench_gen2_recovery as recovery

        recovery.bench.configure_benchmark_runtime()
        from beta_engine.api import gen2_admin

        with (
            patch.object(
                gen2_admin, "uuid4", side_effect=[UUID(int=2350), UUID(int=2351)]
            ),
            patch.object(recovery, "_stats", _profile),
        ):
            report = asyncio.run(run(args, Path(tmp) / "copy.sqlite", cpu, wall))
            if args.launch_clock is not None:
                report["bootstrap_wall"] = wall - args.launch_clock
            print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
