"""Automated Gen II FAX Endurance & Memory Scaling Harness.

Wraps the canonical native Gen II FAX v0.3 multi-season benchmark
(``tools/bench_fax_v03_full_season.py``) without altering sporting rules,
RNG seeds, or Saved schemas.

Features:
  - Streams low-overhead per-week JSONL telemetry (flushed every week)
  - Tracks wall/CPU (user+sys), Preview/Execute/Save deltas, action timings
  - Tracks ordinary & Finals tournament/match counts and exact rally counts
  - Tracks live RSS (VmRSS), VmHWM, ru_maxrss peak RSS, MemAvailable, free disk
  - Tracks live SQLite DB, WAL, and SHM file sizes without checkpoint locking
  - Tracks C++ canonical writer stats deltas (calls, bytes, fallback, verified)
  - Tracks lightweight runtime cache sizes (ranking cache, active editions, GC)
  - Records weekly head_id/head_root so any A/B divergence pinpoints exact week
  - Safety guards for minimum available RAM, free disk, and UTC stop deadline
  - Optional cold reopen, audit_checkpoint, replay_audit, and backup Restore
  - Subcommand ``compare`` to diff two careers/legs at the same ordinal

NOTE: Never commit SQLite databases, checkpoints, or private career data.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.append(str(ROOT / "src"))
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

from tools import bench_fax_v03_full_season as base  # noqa: E402


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_utc(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _proc_status_kb() -> tuple[int, int]:
    """Read (VmRSS_kB, VmHWM_kB) from /proc/self/status on Linux or equivalent Windows counters."""
    if sys.platform == "win32":
        from tools.gen2_benchmark_memory import current_rss_kib

        return current_rss_kib(), base.peak_rss_kib()
    rss_kb = 0
    hwm_kb = 0
    status_path = Path("/proc/self/status")
    if not status_path.exists():
        return rss_kb, hwm_kb
    try:
        for line in status_path.read_text(encoding="ascii", errors="ignore").splitlines():
            if line.startswith("VmRSS:"):
                rss_kb = int(line.split()[1])
            elif line.startswith("VmHWM:"):
                hwm_kb = int(line.split()[1])
    except OSError:
        pass
    return rss_kb, hwm_kb


def _mem_available_mb() -> float | None:
    if sys.platform == "win32":
        from beta_engine.experiment_gen2.inspection_budget import _windows_free

        free = _windows_free()
        if free is None:
            raise OSError("Unable to measure available RAM")
        return round(free / 2**20, 1)
    meminfo = Path("/proc/meminfo")
    if not meminfo.exists():
        return None
    try:
        for line in meminfo.read_text(encoding="ascii", errors="ignore").splitlines():
            if line.startswith("MemAvailable:"):
                return round(int(line.split()[1]) / 1024.0, 1)
    except OSError:
        pass
    return None


def _disk_free_gb(path: Path) -> float:
    probe = path if path.exists() else path.parent
    usage = shutil.disk_usage(probe)
    return round(usage.free / (1024.0 ** 3), 2)


def _cpu_times() -> tuple[float, float]:
    if sys.platform == "win32":
        times = os.times()
        return times.user, times.system
    import resource

    usage = resource.getrusage(resource.RUSAGE_SELF)
    return float(usage.ru_utime), float(usage.ru_stime)


def _file_size(path: Path) -> int:
    try:
        return path.stat().st_size if path.exists() else 0
    except OSError:
        return 0


def _stats_delta(prev: dict[str, Any], curr: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in curr.items():
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            old = prev.get(key, 0)
            if isinstance(old, (int, float)) and not isinstance(old, bool):
                delta = value - old
                if delta != 0:
                    out[key] = round(delta, 6) if isinstance(delta, float) else delta
        elif prev.get(key) != value:
            out[key] = value
    return out


def _latest_continuations(checkpoint):
    """Reverse of GlobalCompetitionCheckpoint.played_continuations without the full tuple."""
    from beta_engine.domain.tournaments.calendar_global_slots import CalendarNativeSportingWeek, GlobalSlot

    for event in reversed(checkpoint.events):
        if not isinstance(event, CalendarNativeSportingWeek):
            yield from reversed(event.accepted if isinstance(event, GlobalSlot) else event.matches)
    yield from reversed(checkpoint.competition_root.played_continuations)


def _count_new_rallies(rt: Any, known_match_ids: set[str], expected_ids: set[str]) -> int:
    """Count rallies for newly played matches in the active window without DB I/O."""
    from tools.rng_v3.fax_logs import _counts

    if not expected_ids.isdisjoint(known_match_ids):
        raise ValueError("Repeated played match in slot telemetry")
    total = 0
    # Scan from the end because a slot's newly played matches are appended.
    remaining = set(expected_ids)
    for item in _latest_continuations(rt.cp):
        mid = item.match_id
        if mid in remaining:
            remaining.remove(mid)
            record = item.result
            if (record is None or record.rally_log is None or record.timeline_log is None
                    or record.stamina_log is None):
                raise ValueError("Missing played result or log")
            rallies, _ = _counts(item)
            total += rallies
            if not remaining:
                break
        elif mid in expected_ids:
            raise ValueError("Duplicate continuation within slot telemetry")
    if remaining:
        raise ValueError("Missing played match in slot telemetry")
    known_match_ids.update(expected_ids)
    return total


def _runtime_introspection(rt: Any) -> dict[str, Any]:
    ranking_cache = getattr(rt, "_ranking_results", None)
    slot_enc = getattr(rt, "_slot_encoding", None)
    return {
        "ranking_cache_len": len(ranking_cache) if ranking_cache is not None else None,
        "active_editions_len": len(rt.state.editions),
        "played_cont_len": rt.cp.played_continuation_count,
        "slot_enc_present": slot_enc is not None,
        "gc_counts": list(gc.get_count()),
    }


def _native_writer_status() -> dict[str, Any]:
    info: dict[str, Any] = {
        "requested_mode": os.environ.get("SQUASH_GEN2_CPP_CANONICAL"),
        "g2_cpp_canonical": os.environ.get("G2_CPP_CANONICAL"),
        "loaded": False,
        "writer_api": None,
        "py_minor": None,
    }
    try:
        from beta_engine.experiment_gen2 import _g2_canonical
        info["loaded"] = True
        info["writer_api"] = getattr(_g2_canonical, "WRITER_API", None)
        info["py_minor"] = getattr(_g2_canonical, "PY_MINOR", None)
        info["module_file"] = str(getattr(_g2_canonical, "__file__", ""))
    except Exception as exc:  # noqa: BLE001
        info["error"] = f"{type(exc).__name__}: {exc}"
    return info


def _check_destinations(db, json_out, jsonl_out):
    if db.is_symlink():
        raise ValueError("Use an independent benchmark database")
    for output in (json_out, jsonl_out):
        base._check_json_destination(output, db)
    if json_out.resolve() == jsonl_out.resolve():
        raise ValueError("Separate weekly and summary destinations required")


def _verified_replay(store, run_id, branch_id, expected):
    """Time replay alone, verifying the same source and complete scope separately."""
    from beta_engine.experiment_gen2.l5audit import replay_audit

    store.assert_same_file()
    version = store.db.execute("PRAGMA data_version").fetchone()
    if tuple(store.branch_head(run_id, branch_id)) != expected:
        raise ValueError("Saved HEAD changed before Replay")
    started = time.perf_counter()
    proof = replay_audit(store, run_id, branch_id, from_anchor=False)
    elapsed = time.perf_counter() - started
    lineage = store.authenticated_lineage(run_id, branch_id, expected_head=expected)
    steps = sum(len(lineage[i][2]["steps"]) for i in range(len(lineage) - 1))
    store.assert_same_file()
    if (store.db.execute("PRAGMA data_version").fetchone() != version
            or proof["head"] != expected[0] or proof["anchor"] != "not-used"
            or proof["started_at"] != lineage[-1][0]
            or proof["revisions"] != len(lineage) - 1
            or proof["steps"] != steps):
        raise ValueError("Incomplete Replay or changed benchmark source")
    return elapsed, proof


def _cmd_run(args: argparse.Namespace) -> int:
    wall_start = time.perf_counter()
    cpu_u0, cpu_s0 = _cpu_times()
    started_utc = _utc_now()
    stop_after = _parse_utc(args.stop_after_utc) if args.stop_after_utc else None

    if args.restore_target_rev is not None and (
        not args.restore_target_rev.strip() or not args.verify_reopen or not args.verify_restore
    ):
        raise ValueError("Explicit Restore target requires reopening and Restore")
    if args.full_replay_audit and not args.verify_reopen:
        raise ValueError("Full Replay requires reopening the measured input")
    _check_destinations(args.db, args.json_out, args.jsonl_out)
    db: Path = args.db.resolve()
    jsonl_out: Path = args.jsonl_out.resolve()
    json_out: Path = args.json_out.resolve()
    jsonl_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    db.parent.mkdir(parents=True, exist_ok=True)

    created = base._resume_metadata(db)
    if created is not None and not args.resume:
        raise FileExistsError(f"Database already exists at {db}; pass --resume to continue it.")
    if created is None and args.resume:
        raise FileNotFoundError(f"--resume requested but no database exists at {db}.")

    base.configure_benchmark_runtime()
    from beta_engine.application.calendar_global_slot_service import slot_inspection
    from beta_engine.application.run_calendar_initial_pool_preview_service import (
        RunCalendarInitialPoolPreviewRequest,
    )
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import native_creation, native_entry_portfolio
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.native_fax_v03_season import (
        build_fax_v03_multi_season_portfolio_document,
        load_fax_v03_design,
    )
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=args.start_year, season_count=args.planned_seasons + 1)
    horizon = clock.weeks_per_year * clock.season_count
    target_ordinal = horizon if args.target_ordinal is None else args.target_ordinal
    if not (0 <= target_ordinal <= horizon):
        raise ValueError(f"target_ordinal {target_ordinal} outside 0..{horizon}")

    doc = build_fax_v03_multi_season_portfolio_document(
        design, clock, first_season_index=1, season_count=args.planned_seasons
    )
    pilot = native_creation._read_edition_document(doc.entities, clock, doc.explicit_scope)
    if len(pilot.all_finals) != args.planned_seasons or not pilot.chronological_closure:
        raise ValueError("Multi-season FAX package does not own expected Finals / chronological closure")
    finals_ids = frozenset(spec.edition_id for spec in pilot.all_finals)

    t_create0 = time.perf_counter()
    if created is not None:
        create_s = 0.0
        print(f"[{args.leg}] RESUME {db} run_id={created['run_id']}", flush=True)
    else:
        gen = RunCalendarInitialPoolPreviewRequest(
            world_package_id="official_fax_world",
            target_pool_size=args.players,
            seed=args.seed,
        )
        preview = native_creation.create(
            db, name=args.run_name, clock=clock, generation=gen, edition_package=doc
        )
        created = native_creation.create(
            db, name=args.run_name, clock=clock, generation=gen, edition_package=doc,
            confirmation=preview["preview_fingerprint"],
        )
        meta_path = db.with_suffix(".meta.json")
        with meta_path.open("x", encoding="utf-8") as dest:
            json.dump({"run_id": created["run_id"], "branch_id": created["branch_id"]}, dest)
        create_s = time.perf_counter() - t_create0
        print(f"[{args.leg}] CREATE {args.players}p {len(doc.entities)}ed in {create_s:.2f}s run_id={created['run_id']}", flush=True)

    run_id = created["run_id"]
    branch_id = created["branch_id"]
    wal_path = db.with_name(db.name + "-wal")
    shm_path = db.with_name(db.name + "-shm")
    native_info = _native_writer_status()

    timers: dict[str, float] = {}
    week_metrics: list[dict[str, Any]] = []
    editions_drawn = 0
    editions_confirmed = 0
    editions_insufficient: list[str] = []
    total_ordinary_matches = 0
    total_rallies = 0
    finals_wall_s = 0.0
    status = "completed"
    stop_reason: str | None = None
    open_s = 0.0
    restore_check: dict[str, Any] | None = None

    with jsonl_out.open("x", encoding="utf-8") as jlog:
        with closing(L5Store(db, run_id=run_id)) as store:
            t_open0 = time.perf_counter()
            with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
                open_s = time.perf_counter() - t_open0
                base._check_frozen_configuration(rt, pilot=pilot, clock=clock, players=args.players, seed=args.seed)
                if rt.state.week.ordinal > target_ordinal:
                    raise ValueError(f"Saved ordinal {rt.state.week.ordinal} exceeds target {target_ordinal}")

                initial_head = (rt.head_id, rt.head_root)
                initial_ordinal = rt.state.week.ordinal
                weekly_rng = getattr(rt.world, "weekly_rng", None)
                numerics = getattr(rt.world, "numerics", None)
                rev_seq = int(rt.head_id.split("-")[-1]) if rt.head_id.startswith("rev-") else 0
                prev_serial_stats = dict(store.serial_encoding_stats)
                known_match_ids: set[str] = set()

                while rt.state.week.ordinal < target_ordinal:
                    # Safety guards before starting the next week
                    mem_avail = _mem_available_mb()
                    disk_free = _disk_free_gb(db)
                    if mem_avail is not None and mem_avail < args.min_mem_mb:
                        status = "safety_stop"
                        stop_reason = f"MemAvailable {mem_avail:.1f} MiB < {args.min_mem_mb:.1f} MiB"
                        print(f"[{args.leg}] SAFETY STOP at ord={rt.state.week.ordinal}: {stop_reason}", flush=True)
                        break
                    if disk_free < args.min_disk_gb:
                        status = "safety_stop"
                        stop_reason = f"Disk free {disk_free:.2f} GiB < {args.min_disk_gb:.2f} GiB"
                        print(f"[{args.leg}] SAFETY STOP at ord={rt.state.week.ordinal}: {stop_reason}", flush=True)
                        break
                    if stop_after is not None and datetime.now(timezone.utc) >= stop_after:
                        status = "deadline_stop"
                        stop_reason = f"Reached UTC deadline {args.stop_after_utc}"
                        print(f"[{args.leg}] DEADLINE STOP at ord={rt.state.week.ordinal}: {stop_reason}", flush=True)
                        break

                    w = rt.state.week
                    t_w0 = time.perf_counter()
                    wu0, ws0 = _cpu_times()
                    prev_prev_s = timers.get("preview_s", 0.0)
                    prev_exec_s = timers.get("execute_s", 0.0)
                    prev_save_s = timers.get("save_s", 0.0)

                    w_entries = w_draws = w_slots = w_matches = w_confirmed = w_rallies = 0
                    w_finals_admissions = w_finals_draws = w_finals_matches = w_finals_confirmed = 0
                    t_entry_s = t_draw_s = t_slot_s = t_confirm_s = 0.0

                    # 1. Entry / schedule / draw
                    while True:
                        due = native_entry_portfolio.pending(rt)
                        if not due:
                            break
                        rev_seq += 1
                        t_step0 = time.perf_counter()
                        res = base._exec_and_save(
                            rt, "resolve-live-entry", due["command_id"],
                            data=due["data"], save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        dt_step = time.perf_counter() - t_step0
                        if due["stage"] == "finals-admission":
                            t_entry_s += dt_step
                            finals_wall_s += dt_step
                            w_finals_admissions += 1
                        elif due["stage"] == "finals-draw":
                            t_draw_s += dt_step
                            finals_wall_s += dt_step
                            w_finals_draws += 1
                        elif due["stage"] == "draw":
                            t_draw_s += dt_step
                            outcome = res.get("entry", {}).get("outcome")
                            if outcome == "drawn":
                                w_draws += 1
                                editions_drawn += 1
                            else:
                                editions_insufficient.append(f"{due['edition_id']}:{outcome}")
                        else:
                            t_entry_s += dt_step
                            w_entries += 1

                    # 2. Match slots
                    while True:
                        ns = slot_inspection(rt.state, rt.cp)
                        if not ns or not ns.get("remaining"):
                            break
                        rev_seq += 1
                        t_step0 = time.perf_counter()
                        res = base._exec_and_save(
                            rt, "next-slot", f"slot-o{w.ordinal}-s{ns['number']}-{rev_seq}",
                            save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        dt_slot = time.perf_counter() - t_step0
                        t_slot_s += dt_slot
                        w_slots += 1
                        n_m, n_f = base._played_slot_counts(ns, res, finals_ids)
                        w_matches += n_m
                        w_finals_matches += n_f
                        total_ordinary_matches += n_m
                        walkovers = set(res["impact"].get("walkover_match_ids", ()))
                        played_ids = {mid for mid in res["match_ids"] if mid not in walkovers}
                        if played_ids:
                            nr = _count_new_rallies(rt, known_match_ids, played_ids)
                            w_rallies += nr
                            total_rallies += nr
                        if n_f and all(row["edition_id"] in finals_ids for row in ns["matches"] if not row["completed"]):
                            finals_wall_s += dt_slot

                    # 3. Confirm completed editions
                    for ed_auth in rt.state.editions:
                        if ed_auth.draw is not None and ed_auth.edition.week == w and not ed_auth.result_confirmed:
                            rev_seq += 1
                            t_step0 = time.perf_counter()
                            base._exec_and_save(
                                rt, "confirm-result", f"confirm-{ed_auth.edition.edition_id}",
                                edition_id=ed_auth.edition.edition_id, save_id=f"rev-{rev_seq:06d}", timers=timers,
                            )
                            dt_confirm = time.perf_counter() - t_step0
                            t_confirm_s += dt_confirm
                            if ed_auth.edition.edition_id in finals_ids:
                                w_finals_confirmed += 1
                                finals_wall_s += dt_confirm
                            else:
                                w_confirmed += 1
                                editions_confirmed += 1

                    # 4. Transition (except terminal week)
                    t_trans0 = time.perf_counter()
                    if w.ordinal + 1 < horizon:
                        rev_seq += 1
                        trans_action = "season-transition" if w.week == clock.weeks_per_year else "transition"
                        base._exec_and_save(
                            rt, trans_action, f"{trans_action}-o{w.ordinal}",
                            save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        t_trans_s = time.perf_counter() - t_trans0
                    else:
                        t_trans_s = 0.0

                    w_wall = time.perf_counter() - t_w0
                    wu1, ws1 = _cpu_times()
                    rss_kb, hwm_kb = _proc_status_kb()
                    peak_rss_kb = base.peak_rss_kib()
                    curr_serial = dict(store.serial_encoding_stats)
                    serial_delta = _stats_delta(prev_serial_stats, curr_serial)
                    prev_serial_stats = curr_serial

                    wm = {
                        "ts_utc": _utc_now(),
                        "leg": args.leg,
                        "season": w.season_index,
                        "week": w.week,
                        "ordinal": w.ordinal,
                        "wall_s": round(w_wall, 4),
                        "cpu_user_s": round(wu1 - wu0, 4),
                        "cpu_sys_s": round(ws1 - ws0, 4),
                        "cpu_total_s": round((wu1 - wu0) + (ws1 - ws0), 4),
                        "preview_s": round(timers.get("preview_s", 0.0) - prev_prev_s, 4),
                        "execute_s": round(timers.get("execute_s", 0.0) - prev_exec_s, 4),
                        "save_s": round(timers.get("save_s", 0.0) - prev_save_s, 4),
                        "entry_s": round(t_entry_s, 4),
                        "draw_s": round(t_draw_s, 4),
                        "slot_s": round(t_slot_s, 4),
                        "confirm_s": round(t_confirm_s, 4),
                        "transition_s": round(t_trans_s, 4),
                        "entries": w_entries,
                        "draws": w_draws,
                        "slots": w_slots,
                        "matches": w_matches,
                        "rallies": w_rallies,
                        "confirmed": w_confirmed,
                        "finals_admissions": w_finals_admissions,
                        "finals_draws": w_finals_draws,
                        "finals_matches": w_finals_matches,
                        "finals_confirmed": w_finals_confirmed,
                        "rss_kb": rss_kb,
                        "hwm_kb": hwm_kb,
                        "peak_rss_kb": peak_rss_kb,
                        "mem_available_mb": mem_avail,
                        "disk_free_gb": disk_free,
                        "db_bytes": _file_size(db),
                        "wal_bytes": _file_size(wal_path),
                        "shm_bytes": _file_size(shm_path),
                        "head_id": rt.head_id,
                        "head_root": rt.head_root,
                        "serial_delta": serial_delta,
                        "runtime": _runtime_introspection(rt),
                        "observer_match_ids": len(known_match_ids),
                    }
                    week_metrics.append(wm)
                    jlog.write(json.dumps(wm) + "\n")
                    jlog.flush()

                    if w.week in (1, 15, 30, 45, 55, 61) or w.ordinal + 1 == target_ordinal:
                        print(
                            f"  [{args.leg}] S{w.season_index} W{w.week:02d} (o={w.ordinal:03d}): "
                            f"wall={w_wall:.2f}s (p={wm['preview_s']:.2f} e={wm['execute_s']:.2f} s={wm['save_s']:.2f}) "
                            f"m={w_matches} r={w_rallies} "
                            f"rss={rss_kb/1024:.0f}MiB peak={peak_rss_kb/1024:.0f}MiB "
                            f"db={wm['db_bytes']/1048576:.1f}MiB wal={wm['wal_bytes']/1048576:.1f}MiB",
                            flush=True,
                        )

                    if w.ordinal + 1 == horizon:
                        break

                t_summary0 = time.perf_counter()
                final_head_id = rt.head_id
                final_head_root = rt.head_root
                final_week = rt.state.week.model_dump(mode="json")
                final_ranking = rt.ranking_at(rt.state.week.ordinal)
                final_ranking_fp = final_ranking.fingerprint if final_ranking is not None else None
                serial_stats = dict(store.serial_encoding_stats)
                l5_runtime_timings = dict(rt.timers)
                finals_summary = tuple({
                    **base._saved_finals_summary(rt, spec=spec),
                    "season_index": spec.week.season_index,
                    "cutoff_week": spec.cutoff_week.model_dump(mode="json"),
                } for spec in rt.native_qmain.all_finals)
                latest_admitted = next((row for row in reversed(finals_summary) if row["source_saved_head"]), None)
                pre_finals_rev_id = latest_admitted["source_saved_head"] if latest_admitted else None
                sporting_counts = base._sporting_counts(
                    rt,
                    session_drawn=editions_drawn,
                    session_confirmed=editions_confirmed,
                    session_matches=total_ordinary_matches,
                    insufficient=editions_insufficient,
                    finals_summary=finals_summary,
                )
                sporting_counts["session_ordinary_editions_insufficient"] = sporting_counts.pop("ordinary_editions_insufficient")
                sporting_counts["session_rallies_counted"] = total_rallies
                for field, weekly in (
                    ("finals_editions_drawn", "finals_draws"),
                    ("finals_editions_confirmed", "finals_confirmed"),
                    ("finals_matches_played", "finals_matches"),
                ):
                    observed = sum(row[weekly] for row in week_metrics)
                    if not 0 <= observed <= sporting_counts[field]:
                        raise ValueError(f"Session Finals telemetry exceeds Saved counts for {field}")
                    sporting_counts["session_" + field] = observed
                sporting_counts["diagnostic_finals_matches_played_this_session"] = (
                    sporting_counts["session_finals_matches_played"]
                )
                saved_summary_s = time.perf_counter() - t_summary0

            db_bytes_before = _file_size(db)
            wal_bytes_before = _file_size(wal_path)
            t_chk0 = time.perf_counter()
            busy, _, _ = store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if busy:
                raise RuntimeError("Busy WAL checkpoint, cannot report a settled database size")
            wal_checkpoint_s = time.perf_counter() - t_chk0
            db_bytes_after = _file_size(db)
            wal_bytes_after = _file_size(wal_path)

    # Close does not release a still-reachable checkpoint. Keep the three
    # semantic decodes separate, as in the main FAX runner.
    del rt, store
    res = ns = ed_auth = final_ranking = None
    cold_reopen_s = audit_s = replay_audit_s = 0.0
    replay_audit_result = None
    verified = args.verify_reopen and status == "completed"
    if verified:
        target = (args.restore_target_rev or pre_finals_rev_id) if args.verify_restore else None
        if args.restore_target_rev is not None and target == final_head_id:
            raise ValueError("Explicit Restore target must precede the measured HEAD")
        gc.collect()
        cold_reopen_s, audit_s, restore_check = base._verify_saved_recovery(
            db, run_id, branch_id, final_head_id, final_head_root,
            target, f"rev-restore-{rev_seq + 1:06d}",
        )
        if args.full_replay_audit:
            gc.collect()
            with closing(L5Store(db, run_id=run_id)) as replay_store:
                replay_audit_s, replay_audit_result = _verified_replay(
                    replay_store, run_id, branch_id, (final_head_id, final_head_root)
                )

    total_wall_s = time.perf_counter() - wall_start
    cpu_u1, cpu_s1 = _cpu_times()
    peak_rss_kb = base.peak_rss_kib()
    rss_kb_end, hwm_kb_end = _proc_status_kb()

    finals_evidence = {"finals_reservations": list(finals_summary)}
    report: dict[str, Any] = {
        "schema_version": "fax_v03_endurance_leg.v1",
        "label": args.label,
        "leg": args.leg,
        "status": status,
        "stop_reason": stop_reason,
        "started_utc": started_utc,
        "finished_utc": _utc_now(),
        "run_id": run_id,
        "branch_id": branch_id,
        "config": {
            "players": args.players,
            "seed": args.seed,
            "start_year": args.start_year,
            "weeks_per_season": clock.weeks_per_year,
            "offset": clock.season_start_year_week,
            "planned_seasons": args.planned_seasons,
            "chronological_closure": True,
            "native_finals": True,
            "portfolio_fingerprint": pilot.fingerprint,
            "owned_editions": len(doc.entities),
            "target_ordinal": target_ordinal,
            "initial_ordinal": initial_ordinal,
            "initial_head": initial_head,
            "weekly_rng": weekly_rng,
            "numerics": numerics,
            "cpp_canonical": os.environ.get("SQUASH_GEN2_CPP_CANONICAL"),
            "slot_workers_requested": os.environ.get("SQUASH_GEN2_SLOT_WORKERS", "1"),
            "python_version": sys.version,
        },
        "native_cpp_writer": native_info,
        "totals": {
            "total_wall_s": round(total_wall_s, 4),
            "cpu_user_s": round(cpu_u1 - cpu_u0, 4),
            "cpu_sys_s": round(cpu_s1 - cpu_s0, 4),
            "total_cpu_s": round((cpu_u1 - cpu_u0) + (cpu_s1 - cpu_s0), 4),
            "create_s": round(create_s, 4),
            "open_s": round(open_s, 4),
            "finals_wall_s": round(finals_wall_s, 4),
            "saved_summary_s": round(saved_summary_s, 4),
            "cold_reopen_s": round(cold_reopen_s, 4),
            "audit_checkpoint_s": round(audit_s, 4),
            "replay_audit_s": round(replay_audit_s, 4),
            "wal_checkpoint_s": round(wal_checkpoint_s, 4),
            "rss_end_kb": rss_kb_end,
            "hwm_end_kb": hwm_kb_end,
            "peak_rss_kb": peak_rss_kb,
            "peak_rss_mb": round(peak_rss_kb / 1024.0, 2),
        },
        "sporting_counts": sporting_counts,
        "phase_timers": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in sorted(timers.items())},
        "l5_runtime_timings": l5_runtime_timings,
        "serialization": serial_stats,
        "sqlite": {
            "db_bytes_before_checkpoint": db_bytes_before,
            "wal_bytes_before_checkpoint": wal_bytes_before,
            "db_bytes_after_checkpoint": db_bytes_after,
            "wal_bytes_after_checkpoint": wal_bytes_after,
            "db_mb_after_checkpoint": round(db_bytes_after / (1024 * 1024), 2),
        },
        "integrity": {
            "final_head_id": final_head_id,
            "final_head_root": final_head_root,
            "final_week": final_week,
            "final_ranking_fingerprint": final_ranking_fp,
            "restore_check": restore_check,
            "reopen_verified": verified,
            "restore_requested": args.verify_reopen and args.verify_restore,
            "restore_status": ("verified" if restore_check is not None else
                               "no_prior_target" if verified and args.verify_restore else
                               "stopped" if status != "completed" else "disabled"),
            "replay_requested": args.full_replay_audit,
            "replay_audit_ok": True if replay_audit_result is not None else None,
            "replay_proof": replay_audit_result,
        },
        **finals_evidence,
        "session_by_season": base._season_session_metrics(week_metrics),
        "jsonl_path": str(jsonl_out),
        "weeks_observed": len(week_metrics),
    }
    report["saved_state_digest"] = canonical_hash({
        "final_head_root": final_head_root,
        "final_ranking_fingerprint": final_ranking_fp,
        "ordinary_editions_drawn": sporting_counts["ordinary_editions_drawn"],
        "ordinary_editions_confirmed": sporting_counts["ordinary_editions_confirmed"],
        "persisted_matches_played": sporting_counts["persisted_matches_played"],
        **finals_evidence,
    })

    with json_out.open("x", encoding="utf-8") as dest:
        json.dump(report, dest, indent=2)
    print(
        f"[{args.leg}] DONE status={status} head={final_head_id} root={final_head_root[:16]} "
        f"wall={total_wall_s:.2f}s peak_rss={peak_rss_kb/1024:.1f}MiB "
        f"db={db_bytes_after/1048576:.1f}MiB reopen={cold_reopen_s:.2f}s audit={audit_s:.2f}s",
        flush=True,
    )
    return 0 if status == "completed" else 2


def _load_jsonl_by_ordinal(paths: list[Path]) -> dict[int, dict[str, Any]]:
    rows: dict[int, dict[str, Any]] = {}
    for p in paths:
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            ordinal = row["ordinal"]
            if type(ordinal) is not int or ordinal < 0 or (rows and ordinal != next(reversed(rows)) + 1):
                raise ValueError("Invalid, duplicate, skipped or unordered weekly ordinal")
            if (row["season"], row["week"]) != (ordinal // 61, ordinal % 61 + 1):
                raise ValueError("Expected FAX W61 calendar")
            rows[ordinal] = row
    if not rows:
        raise ValueError("Missing weekly observations")
    return rows


def _check_weekly_end(rows, report):
    end = next(reversed(rows))
    final = report["integrity"]
    config = report["config"]
    # A resumed run may supply contiguous files for earlier sessions too.
    if (end + 1 != config["target_ordinal"]
            or rows[end]["head_id"] != final["final_head_id"]
            or rows[end]["head_root"] != final["final_head_root"]
            or not 0 < report["weeks_observed"] <= len(rows)):
        raise ValueError("Weekly coverage does not reach the reported Saved result")
    start = config.get("initial_ordinal")
    if start is not None and end + 1 - start != report["weeks_observed"]:
        raise ValueError("Reported interval does not match the observed week count")
    if start is not None and start - 1 in rows:
        previous = rows[start - 1]
        if [previous["head_id"], previous["head_root"]] != config["initial_head"]:
            raise ValueError("Resume point differs from previous weekly HEAD")


def _recovery_identity(evidence):
    """Only deterministic fields. The original HEAD alone cannot identify a Restore on a copy."""
    replay = evidence.get("replay_proof")
    if evidence.get("replay_requested"):
        if (evidence.get("replay_audit_ok") is not True or not isinstance(replay, dict)
                or replay.get("head") != evidence["final_head_id"] or replay.get("anchor") != "not-used"
                or not replay.get("started_at") or type(replay.get("revisions")) is not int
                or type(replay.get("steps")) is not int or min(replay["steps"], replay["revisions"]) < 0):
            raise ValueError("Missing or invalid requested Replay evidence")
    elif replay is not None or evidence.get("replay_audit_ok") is True:
        raise ValueError("Unrequested Replay evidence")
    restored = evidence.get("restore_check")
    status = evidence.get("restore_status")
    if status is not None and (status == "verified") != (restored is not None):
        raise ValueError("Inconsistent Restore status")
    if restored is None:
        return None
    names = ("scope", "target_revision_id", "target_root", "restored_head_id", "restored_head_root")
    if (not isinstance(restored, dict) or restored.get("scope") != "isolated_sqlite_backup"
            or any(not restored.get(k) for k in names)):
        raise ValueError("Missing Restore evidence")
    return {key: restored[key] for key in names}


def _cmd_compare(args: argparse.Namespace) -> int:
    rep_a = json.loads(args.report_a.read_text(encoding="utf-8"))
    rep_b = json.loads(args.report_b.read_text(encoding="utf-8"))

    checks: list[dict[str, Any]] = []

    def check(name: str, val_a: Any, val_b: Any) -> None:
        checks.append({
            "field": name,
            "match": val_a == val_b,
            "a": val_a,
            "b": val_b,
        })

    if bool(args.jsonl_a) != bool(args.jsonl_b):
        raise ValueError("Provide both weekly streams or neither")
    if any(r["status"] != "completed" for r in (rep_a, rep_b)):
        raise ValueError("Stopped runs cannot establish completed parity")
    check("integrity.restore_identity", _recovery_identity(rep_a["integrity"]),
          _recovery_identity(rep_b["integrity"]))
    for field in ("reopen_verified", "restore_status", "replay_requested", "replay_audit_ok", "replay_proof"):
        check(f"integrity.{field}", rep_a["integrity"].get(field), rep_b["integrity"].get(field))
    for field in ("weekly_rng", "numerics", "target_ordinal"):
        if (field in rep_a["config"]) != (field in rep_b["config"]):
            raise ValueError(f"Different configuration coverage for {field}")
        check(f"config.{field}", rep_a["config"].get(field), rep_b["config"].get(field))
    check("config.portfolio_fingerprint", rep_a["config"]["portfolio_fingerprint"], rep_b["config"]["portfolio_fingerprint"])
    check("config.players", rep_a["config"]["players"], rep_b["config"]["players"])
    check("config.seed", rep_a["config"]["seed"], rep_b["config"]["seed"])
    check("config.planned_seasons", rep_a["config"]["planned_seasons"], rep_b["config"]["planned_seasons"])
    check("integrity.final_week", rep_a["integrity"]["final_week"], rep_b["integrity"]["final_week"])
    check("integrity.final_head_id", rep_a["integrity"]["final_head_id"], rep_b["integrity"]["final_head_id"])
    check("integrity.final_head_root", rep_a["integrity"]["final_head_root"], rep_b["integrity"]["final_head_root"])
    check("integrity.final_ranking_fingerprint", rep_a["integrity"]["final_ranking_fingerprint"], rep_b["integrity"]["final_ranking_fingerprint"])
    check("saved_state_digest", rep_a["saved_state_digest"], rep_b["saved_state_digest"])

    for k in (
        "ordinary_editions_drawn",
        "ordinary_editions_confirmed",
        "ordinary_matches_played",
        "finals_editions_drawn",
        "finals_editions_confirmed",
        "finals_matches_played",
        "persisted_matches_played",
    ):
        check(f"sporting_counts.{k}", rep_a["sporting_counts"][k], rep_b["sporting_counts"][k])

    check("finals_reservations", rep_a["finals_reservations"], rep_b["finals_reservations"])

    first_divergence = None
    weekly_compared = 0
    if args.jsonl_a and args.jsonl_b:
        wa = _load_jsonl_by_ordinal(args.jsonl_a)
        wb = _load_jsonl_by_ordinal(args.jsonl_b)
        _check_weekly_end(wa, rep_a)
        _check_weekly_end(wb, rep_b)
        if wa.keys() != wb.keys():
            raise ValueError("Weekly streams cover different intervals")
        common = sorted(wa)
        weekly_compared = len(common)
        for o in common:
            fields = ("head_root", "head_id", "matches", "rallies", "slots", "confirmed",
                      "entries", "draws", "finals_matches", "finals_draws", "finals_admissions", "finals_confirmed")
            different = [key for key in fields if wa[o][key] != wb[o][key]]
            if different:
                first_divergence = {
                    "ordinal": o,
                    "different_fields": different,
                    "season": wa[o]["season"],
                    "week": wa[o]["week"],
                    "a_head_id": wa[o]["head_id"],
                    "b_head_id": wb[o]["head_id"],
                    "a_head_root": wa[o]["head_root"],
                    "b_head_root": wb[o]["head_root"],
                }
                break
        checks.append({
            "field": "weekly_head_roots",
            "match": first_divergence is None and len(common) > 0,
            "compared_weeks": weekly_compared,
            "first_divergence": first_divergence,
        })

    all_match = all(c["match"] for c in checks)
    result = {
        "schema_version": "fax_v03_endurance_compare.v1",
        "all_match": all_match,
        "report_a": str(args.report_a),
        "report_b": str(args.report_b),
        "checks": checks,
    }
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("x", encoding="utf-8") as destination:
            json.dump(result, destination, indent=2)
    print(json.dumps(result, indent=2))
    return 0 if all_match else 2


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_p = sub.add_parser("run", help="Create or resume a native multi-season FAX endurance leg.")
    run_p.add_argument("--label", required=True)
    run_p.add_argument("--run-name", default="FAX v0.3 Endurance Benchmark",
                       help="Display name hashed into run_id; keep identical across A/B determinism comparisons.")
    run_p.add_argument("--leg", required=True)
    run_p.add_argument("--db", type=Path, required=True)
    run_p.add_argument("--jsonl-out", type=Path, required=True)
    run_p.add_argument("--json-out", type=Path, required=True)
    run_p.add_argument("--players", type=int, default=1040)
    run_p.add_argument("--seed", type=int, default=2030001)
    run_p.add_argument("--start-year", type=int, default=2030)
    run_p.add_argument("--planned-seasons", type=int, default=4)
    run_p.add_argument("--target-ordinal", type=int, default=None)
    run_p.add_argument("--resume", action="store_true")
    run_p.add_argument("--verify-reopen", action=argparse.BooleanOptionalAction, default=True)
    run_p.add_argument("--verify-restore", action=argparse.BooleanOptionalAction, default=True)
    run_p.add_argument("--restore-target-rev", default=None)
    run_p.add_argument("--full-replay-audit", action="store_true")
    run_p.add_argument("--min-mem-mb", type=float, default=1536.0)
    run_p.add_argument("--min-disk-gb", type=float, default=5.0)
    run_p.add_argument("--stop-after-utc", default=None)

    cmp_p = sub.add_parser("compare", help="Compare two endurance leg reports and optional weekly JSONLs.")
    cmp_p.add_argument("--report-a", type=Path, required=True)
    cmp_p.add_argument("--report-b", type=Path, required=True)
    cmp_p.add_argument("--jsonl-a", type=Path, nargs="*", default=[])
    cmp_p.add_argument("--jsonl-b", type=Path, nargs="*", default=[])
    cmp_p.add_argument("--out", type=Path, default=None)

    args = parser.parse_args()
    if args.cmd == "run":
        return _cmd_run(args)
    return _cmd_compare(args)


if __name__ == "__main__":
    raise SystemExit(main())
