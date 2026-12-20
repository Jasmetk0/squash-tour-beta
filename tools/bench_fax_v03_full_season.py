"""Native Gen II FAX v0.3 Full-Season Runner & Telemetry Benchmark.

Runs a complete native Gen II (L5Store/L5Runtime, zero Gen I migration)
FAX v0.3 reference season:
  - 1,040 players (official_fax_world)
  - 61 weeks (W=61, SW1=YW37; Season 0 preseason + complete Season 1 SW01..SW61)
  - 76 tournaments: 75 ordinary Q/Main editions (v8 EntryPortfolio) +
    76th tournament FAX Finals (WTF, SW55, 8 players, 2x4 BO3 groups + BO5 KO)

Collects detailed phase telemetry:
  - Total wall time & CPU time
  - Per-week & per-tournament timings (entry, draw, match slots, confirm, transition, save)
  - MatchEngine & RNG counts/times
  - Serialization/deserialization stats (_g2_canonical)
  - SQLite DB size & WAL size (before/after checkpoint)
  - Cold reopen, checkpoint audit, and Restore round-trip timings
  - Peak RSS (KB/MB)

NOTE: Do not publish proprietary FAX career data or SQLite checkpoints to public artifacts.
"""
from __future__ import annotations

import argparse
import json
import os
import resource
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.append(str(ROOT / "src"))

from beta_engine.experiment_gen2.internal import configure_internal_runtime

os.environ.setdefault("SQUASH_GEN2_CPP_CANONICAL", "on")
configure_internal_runtime()

from beta_engine.application.calendar_tour_contracts import (
    CalendarTourCommand,
    CalendarTourCommit,
)
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import (
    native_creation,
    native_entry_portfolio,
)
from beta_engine.experiment_gen2.l5audit import audit_checkpoint
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_fax_v03_season import (
    build_fax_v03_ordinary_portfolio_document,
    execute_fax_v03_finals_from_runtime,
    load_fax_v03_design,
)
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime


def _file_size(path: Path) -> int:
    return path.stat().st_size if path.exists() else 0


def _benchmark_paths(db: Path) -> tuple[Path, ...]:
    return (
        db, db.with_suffix(".meta.json"),
        *(db.with_name(db.name + suffix) for suffix in ("-wal", "-shm", "-journal")),
    )


def _path_present(path: Path) -> bool:
    # Broken symlinks are occupied destinations too.
    return path.exists() or path.is_symlink()


def _resume_metadata(db: Path) -> dict[str, Any] | None:
    """Never delete an occupied path in order to start a new benchmark."""
    database, meta, *sidecars = _benchmark_paths(db)
    if not any(_path_present(path) for path in (database, meta, *sidecars)):
        return None
    if (
        database.is_symlink() or meta.is_symlink() or any(p.is_symlink() for p in sidecars)
        or not database.is_file() or not meta.is_file()
    ):
        raise FileExistsError(
            "Existing benchmark database/metadata/sidecar is incomplete or unsafe; "
            "preserve all files and use a separate empty destination or a complete copy."
        )
    if any(_path_present(p) and (not p.is_file() or p.stat().st_nlink != 1) for p in sidecars):
        raise FileExistsError("Benchmark SQLite sidecar is not an independent regular file")
    if database.stat().st_nlink != 1:
        raise FileExistsError("Benchmark database is hard-linked; use an independent copy")
    created = json.loads(meta.read_text(encoding="utf-8"))
    if not isinstance(created, dict) or any(
        not isinstance(created.get(key), str) or not created[key].strip()
        for key in ("run_id", "branch_id")
    ):
        raise ValueError("Invalid benchmark resume metadata; original files left untouched")
    return created


def _check_json_destination(output: Path, db: Path | None) -> None:
    """Check before a long simulation; exclusive creation also protects at write time."""
    if _path_present(output):
        raise FileExistsError(f"Telemetry output already exists: {output}")
    if db is not None and output.resolve() in {path.resolve() for path in _benchmark_paths(db)}:
        raise ValueError("Telemetry output must not alias the database, metadata or SQLite sidecar")


def _saved_ordinary_counts(rt: L5Runtime) -> tuple[int, int, int]:
    """The diagnostic FAX bridge has only ordinary matches in the L5 ledger.

    Gen II prefix closing moves confirmed Editions and played matches out of
    the active window. The authenticated decoded summary and closed sequence
    length represent those archived records; the unpatched checkpoint property
    represents the remaining open matches. Do not mix in session counts.
    """
    if rt.pending:
        raise ValueError("Benchmark counts require a fully Saved runtime")
    closed_editions = rt.closed["tour.editions"].base
    closed_matches = rt.summary.get("closed_played", 0)
    active_editions = rt.state.editions
    return (
        closed_editions + sum(a.draw is not None for a in active_editions),
        closed_editions + sum(a.result_confirmed for a in active_editions),
        closed_matches + len(rt.cp.played_continuations),
    )


def _sporting_counts(rt: L5Runtime, *, session_drawn: int, session_confirmed: int,
                     session_matches: int, insufficient: list[str],
                     finals_summary: dict[str, Any] | None) -> dict[str, Any]:
    drawn, confirmed, matches = _saved_ordinary_counts(rt)
    if not (0 <= session_drawn <= drawn and 0 <= session_confirmed <= confirmed
            and 0 <= session_matches <= matches and confirmed <= drawn):
        raise ValueError("Session telemetry exceeds the Saved sporting counts")
    finals_matches = (finals_summary["group_match_count"] + finals_summary["knockout_match_count"]
                      if finals_summary else 0)
    return {
        "ordinary_editions_drawn": drawn,
        "ordinary_editions_confirmed": confirmed,
        "ordinary_matches_played": matches,
        "ordinary_editions_insufficient": insufficient,
        "session_ordinary_editions_drawn": session_drawn,
        "session_ordinary_editions_confirmed": session_confirmed,
        "session_ordinary_matches_played": session_matches,
        # Keep the older totals for report consumers, but distinguish the bridge
        # from real persisted competition. It may be absent on a later resume.
        "finals_matches_played": finals_matches,
        "diagnostic_finals_matches_played_this_session": finals_matches,
        "persisted_matches_played": matches,
        "total_matches_played": matches + finals_matches,
    }


def _exec_and_save(
    rt: L5Runtime,
    action: str,
    command_id: str,
    *,
    edition_id: str | None = None,
    data: dict[str, Any] | None = None,
    save_id: str | None = None,
    timers: dict[str, float],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    view = rt.tour_view()
    cmd = CalendarTourCommand(
        command_id=command_id,
        action=action,
        edition_id=edition_id,
        data=data or {},
        expected_saved_head=view["saved_head_revision_id"],
        expected_checkpoint_fingerprint=view["checkpoint_fingerprint"],
        expected_tour_fingerprint=view["tour_fingerprint"],
        seed=231,
        operator_label="FAX v0.3 Benchmark",
        audit_reason=f"FAX v0.3 native benchmark: {action}",
    )
    t_prev0 = time.perf_counter()
    preview = rt.preview_payload(cmd)
    t_prev = time.perf_counter() - t_prev0
    req = CalendarTourCommit(
        command=cmd,
        expected_preview_fingerprint=preview["preview_fingerprint"],
        explicit_confirmation=True,
    )
    t_exec0 = time.perf_counter()
    res = rt.execute(req)
    t_exec = time.perf_counter() - t_exec0
    t_save = 0.0
    if save_id is not None:
        t_save0 = time.perf_counter()
        rt.save(save_id)
        t_save = time.perf_counter() - t_save0
    timers["preview_s"] = timers.get("preview_s", 0.0) + t_prev
    timers["execute_s"] = timers.get("execute_s", 0.0) + t_exec
    timers["save_s"] = timers.get("save_s", 0.0) + t_save
    timers[f"action:{action}_s"] = timers.get(f"action:{action}_s", 0.0) + (time.perf_counter() - t0)
    timers[f"action:{action}_n"] = timers.get(f"action:{action}_n", 0) + 1
    return res


def run_benchmark(
    *,
    players: int = 1040,
    seed: int = 2030001,
    start_year: int = 2030,
    target_ordinal: int = 122,
    db_path: Path | None = None,
    run_finals: bool = True,
    verify_reopen_restore: bool = True,
    verbose: bool = True,
) -> dict[str, Any]:
    os.environ.setdefault("SQUASH_GEN2_CPP_CANONICAL", "on")
    configure_internal_runtime()

    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=start_year, season_count=2)

    temp_ctx = tempfile.TemporaryDirectory(prefix="fax-v03-bench-") if db_path is None else None
    try:
        db = Path(temp_ctx.name) / "fax_v03_season.sqlite" if temp_ctx is not None else db_path
        meta_path = db.with_suffix(".meta.json")
        timers: dict[str, float] = {}

        t_create0 = time.perf_counter()
        created = _resume_metadata(db)
        if created is not None:
            create_s = 0.0
            if verbose:
                print(f"[resume] {db} run_id={created['run_id']}", flush=True)
        else:
            doc = build_fax_v03_ordinary_portfolio_document(design, clock, target_season_index=1)
            gen = RunCalendarInitialPoolPreviewRequest(
                world_package_id="official_fax_world",
                target_pool_size=players,
                seed=seed,
            )
            preview = native_creation.create(
                db, name="FAX v0.3 Full Season Benchmark", clock=clock, generation=gen, edition_package=doc,
            )
            created = native_creation.create(
                db, name="FAX v0.3 Full Season Benchmark", clock=clock, generation=gen, edition_package=doc,
                confirmation=preview["preview_fingerprint"],
            )
            # A competing or unrelated sidecar must not be overwritten either.
            with meta_path.open("x", encoding="utf-8") as destination:
                json.dump({"run_id": created["run_id"], "branch_id": created["branch_id"]}, destination)
            create_s = time.perf_counter() - t_create0
            if verbose:
                print(
                    f"[create] {players} players, 75 ordinary editions in {create_s:.2f}s (run_id={created['run_id']})",
                    flush=True,
                )

        run_id = created["run_id"]
        branch_id = created["branch_id"]

        week_metrics: list[dict[str, Any]] = []
        editions_drawn = 0
        editions_insufficient: list[str] = []
        editions_confirmed = 0
        total_ordinary_matches = 0
        finals_summary_dict: dict[str, Any] | None = None
        finals_wall_s = 0.0
        restore_check: dict[str, Any] | None = None
        pre_finals_rev_id: str | None = None
        pre_finals_root: str | None = None

        with closing(L5Store(db, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
                rev_seq = int(rt.head_id.split("-")[-1]) if rt.head_id.startswith("rev-") else 0
                while rt.state.week.ordinal < target_ordinal:
                    w = rt.state.week
                    t_w0 = time.perf_counter()
                    w_entries = 0
                    w_draws = 0
                    w_slots = 0
                    w_matches = 0
                    w_confirmed = 0
                    t_entry_s = 0.0
                    t_draw_s = 0.0
                    t_slot_s = 0.0
                    t_confirm_s = 0.0

                    # 1. Pending automatic entry / schedule / draw
                    while True:
                        due = native_entry_portfolio.pending(rt)
                        if not due:
                            break
                        rev_seq += 1
                        t_step0 = time.perf_counter()
                        res = _exec_and_save(
                            rt, "resolve-live-entry", due["command_id"],
                            data=due["data"], save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        dt_step = time.perf_counter() - t_step0
                        if due["stage"] == "draw":
                            t_draw_s += dt_step
                            outcome = res.get("entry", {}).get("outcome")
                            if outcome == "drawn":
                                w_draws += 1
                                editions_drawn += 1
                            else:
                                editions_insufficient.append(f"{due['edition_id']}:{outcome}")
                                if verbose:
                                    print(f"  [WARN] draw {due['edition_id']} outcome={outcome}", flush=True)
                        else:
                            t_entry_s += dt_step
                            w_entries += 1

                    # 2. Pending match slots
                    from beta_engine.application.calendar_global_slot_service import (
                        slot_inspection,
                    )

                    while True:
                        ns = slot_inspection(rt.state, rt.cp)
                        if not ns or not ns.get("remaining"):
                            break
                        rev_seq += 1
                        t_step0 = time.perf_counter()
                        _exec_and_save(
                            rt, "next-slot", f"slot-o{w.ordinal}-s{ns['number']}-{rev_seq}",
                            save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        t_slot_s += time.perf_counter() - t_step0
                        w_slots += 1
                        n_m = int(ns["remaining"])
                        w_matches += n_m
                        total_ordinary_matches += n_m

                    # 3. Confirm any completed editions whose terminal week is this week
                    for ed_auth in rt.state.editions:
                        if (
                            ed_auth.draw is not None
                            and ed_auth.edition.week == w
                            and not ed_auth.result_confirmed
                        ):
                            rev_seq += 1
                            t_step0 = time.perf_counter()
                            _exec_and_save(
                                rt, "confirm-result", f"confirm-{ed_auth.edition.edition_id}",
                                edition_id=ed_auth.edition.edition_id, save_id=f"rev-{rev_seq:06d}", timers=timers,
                            )
                            t_confirm_s += time.perf_counter() - t_step0
                            w_confirmed += 1
                            editions_confirmed += 1

                    # 4. At Season 1 SW55 (ordinal 115), execute FAX v0.3 Finals (76th tournament)
                    if run_finals and w.season_index == 1 and w.week == 55 and finals_summary_dict is None:
                        pre_finals_rev_id = rt.head_id
                        pre_finals_root = rt.head_root
                        t_f0 = time.perf_counter()
                        finals_res = execute_fax_v03_finals_from_runtime(
                            rt, design, target_season_index=1,
                            command_id="fax-v03-finals-sw55", topology_seed=180, match_seed=seed + 55,
                        )
                        finals_wall_s = time.perf_counter() - t_f0
                        finals_summary_dict = finals_res.to_summary_dict()
                        if verbose:
                            print(
                                f"  [FINALS SW55] champion={finals_res.champion_player_id} "
                                f"finalist={finals_res.finalist_player_id} "
                                f"matches={len(finals_res.group_results)}+{len(finals_res.knockout_results)} "
                                f"({finals_wall_s:.3f}s)",
                                flush=True,
                            )

                    # 5. Week / Season transition (unless we reached the last week of the Run)
                    t_trans0 = time.perf_counter()
                    if w.ordinal + 1 < clock.weeks_per_year * clock.season_count:
                        rev_seq += 1
                        trans_action = "season-transition" if w.week == clock.weeks_per_year else "transition"
                        _exec_and_save(
                            rt, trans_action, f"{trans_action}-o{w.ordinal}",
                            save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        t_trans_s = time.perf_counter() - t_trans0
                    else:
                        t_trans_s = 0.0
                        break

                    w_wall = time.perf_counter() - t_w0
                    wm = {
                        "season": w.season_index,
                        "week": w.week,
                        "ordinal": w.ordinal,
                        "wall_s": round(w_wall, 4),
                        "entry_s": round(t_entry_s, 4),
                        "draw_s": round(t_draw_s, 4),
                        "slot_s": round(t_slot_s, 4),
                        "confirm_s": round(t_confirm_s, 4),
                        "transition_s": round(t_trans_s, 4),
                        "entries": w_entries,
                        "draws": w_draws,
                        "slots": w_slots,
                        "matches": w_matches,
                        "confirmed": w_confirmed,
                    }
                    week_metrics.append(wm)
                    if verbose and (w_entries or w_draws or w_slots or w_confirmed or w.ordinal >= 54 or w.ordinal % 10 == 0):
                        print(
                            f"  S{w.season_index} W{w.week:02d} (ord={w.ordinal:03d}): "
                            f"entries={w_entries} draws={w_draws} slots={w_slots} matches={w_matches} "
                            f"confirmed={w_confirmed} wall={w_wall:.2f}s "
                            f"(e={t_entry_s:.2f} d={t_draw_s:.2f} m={t_slot_s:.2f} c={t_confirm_s:.2f} t={t_trans_s:.2f})",
                            flush=True,
                        )

                final_head_id = rt.head_id
                final_head_root = rt.head_root
                final_week = rt.state.week.model_dump(mode="json")
                final_ranking = rt.ranking_at(rt.state.week.ordinal)
                final_ranking_fp = final_ranking.fingerprint if final_ranking is not None else None
                serial_stats = dict(store.serial_encoding_stats)
                l5_runtime_timings = dict(getattr(rt, "timings", {}))
                sporting_counts = _sporting_counts(
                    rt, session_drawn=editions_drawn, session_confirmed=editions_confirmed,
                    session_matches=total_ordinary_matches, insufficient=editions_insufficient,
                    finals_summary=finals_summary_dict,
                )

            # SQLite sizes before & after WAL checkpoint
            wal_path = db.with_name(db.name + "-wal")
            db_bytes_before = _file_size(db)
            wal_bytes_before = _file_size(wal_path)
            t_chk0 = time.perf_counter()
            store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
            wal_checkpoint_s = time.perf_counter() - t_chk0
            db_bytes_after = _file_size(db)
            wal_bytes_after = _file_size(wal_path)

        # Cold reopen + audit_checkpoint + Restore verification
        cold_reopen_s = 0.0
        audit_s = 0.0
        if verify_reopen_restore:
            t_reopen0 = time.perf_counter()
            with (
                closing(L5Store(db, run_id=run_id)) as store2,
                closing(L5Runtime.open(store2, run_id, branch_id)) as rt2,
            ):
                    cold_reopen_s = time.perf_counter() - t_reopen0
                    assert rt2.head_id == final_head_id
                    assert rt2.head_root == final_head_root
                    t_aud0 = time.perf_counter()
                    audit_checkpoint(store2, run_id, rt2.head_id, rt2.head_root)
                    audit_s = time.perf_counter() - t_aud0
                    if pre_finals_rev_id is not None and pre_finals_rev_id != final_head_id:
                        t_rest0 = time.perf_counter()
                        rt2.restore(
                            pre_finals_rev_id,
                            f"rev-restore-{rev_seq + 1:06d}",
                            previous_viewer_branch_id=branch_id,
                            restored_viewer_branch_id=branch_id,
                        )
                        restore_s = time.perf_counter() - t_rest0
                        restore_check = {
                            "target_revision_id": pre_finals_rev_id,
                            "target_root": pre_finals_root,
                            "restored_head_id": rt2.head_id,
                            "restore_s": round(restore_s, 4),
                        }

        total_wall_s = time.perf_counter() - wall_start
        total_cpu_s = time.process_time() - cpu_start
        peak_rss_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

        s0_wall = sum(m["wall_s"] for m in week_metrics if m["season"] == 0)
        s1_wall = sum(m["wall_s"] for m in week_metrics if m["season"] == 1)

        report = {
            "schema_version": "fax_v03_full_season_benchmark.v2",
            "config": {
                "players": players,
                "seed": seed,
                "start_year": start_year,
                "weeks_per_season": 61,
                "offset": 37,
                "target_ordinal": target_ordinal,
                "cpp_canonical": os.environ.get("G2_CPP_CANONICAL"),
                "slot_workers_requested": os.environ.get("SQUASH_GEN2_SLOT_WORKERS", "1"),
            },
            "totals": {
                "total_wall_s": round(total_wall_s, 4),
                "total_cpu_s": round(total_cpu_s, 4),
                "create_s": round(create_s, 4),
                "season0_preseason_wall_s": round(s0_wall, 4),
                "season1_wall_s": round(s1_wall, 4),
                "finals_wall_s": round(finals_wall_s, 4),
                "cold_reopen_s": round(cold_reopen_s, 4),
                "audit_checkpoint_s": round(audit_s, 4),
                "wal_checkpoint_s": round(wal_checkpoint_s, 4),
                "peak_rss_kb": peak_rss_kb,
                "peak_rss_mb": round(peak_rss_kb / 1024.0, 2),
                "cpu_and_rss_scope": "main_process_only_workers_excluded",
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
            },
            "finals": finals_summary_dict,
            "weeks": week_metrics,
        }
        report["saved_state_digest"] = canonical_hash({
            "final_head_root": final_head_root,
            "final_ranking_fingerprint": final_ranking_fp,
            "ordinary_editions_drawn": sporting_counts["ordinary_editions_drawn"],
            "ordinary_editions_confirmed": sporting_counts["ordinary_editions_confirmed"],
            "persisted_matches_played": sporting_counts["persisted_matches_played"],
        })
        # Diagnostic session digest; not a replay/segmentation equivalence witness.
        report["combined_digest"] = canonical_hash({
            "final_head_root": final_head_root,
            "final_ranking_fingerprint": final_ranking_fp,
            "sporting_counts": report["sporting_counts"],
            "finals": finals_summary_dict,
        })
        return report
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, default=1040)
    parser.add_argument("--seed", type=int, default=2030001)
    parser.add_argument("--start-year", type=int, default=2030)
    parser.add_argument("--target-ordinal", type=int, default=122)
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--no-finals", action="store_true")
    parser.add_argument("--no-reopen-check", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if args.json_out is not None:
        _check_json_destination(args.json_out, args.db)

    report = run_benchmark(
        players=args.players,
        seed=args.seed,
        start_year=args.start_year,
        target_ordinal=args.target_ordinal,
        db_path=args.db,
        run_finals=not args.no_finals,
        verify_reopen_restore=not args.no_reopen_check,
        verbose=not args.quiet,
    )
    if args.json_out is not None:
        with args.json_out.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "weeks"}, indent=2))


if __name__ == "__main__":
    main()
