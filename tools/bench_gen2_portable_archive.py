"""Benchmark Gen II Portable Archives (Full, Custom, Compact): time, size, RAM, temp disk & hotspots.

Builds a disposable multi-season, multi-branch synthetic Gen II L5 career in a
temporary directory using production ``native_creation.create`` and ``L5Runtime``,
then measures export preview, export write, validation, standalone import, and
cold reopen in a fresh child OS process. Never touches production databases.
"""

from __future__ import annotations

import argparse
import cProfile
import gc
import json
import pstats
import shutil
import subprocess
import sys
import tracemalloc
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from beta_engine.application.calendar_tour_service import CalendarTourCommand
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.native_creation import create
from beta_engine.experiment_gen2.portable_archive import (
    COMPACT_SNAPSHOT_FORMAT,
    CUSTOM_ARCHIVE_FORMAT,
    FORMAT_TO_SCOPE,
    FULL_ARCHIVE_FORMAT,
    export_compact_snapshot,
    export_custom_archive,
    export_full_archive,
    import_standalone_archive,
    preview_compact_snapshot,
    preview_custom_export,
    preview_full_export,
    validate_archive_file,
)
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib
from tools.gen2_portable_cold_probe import elapsed, sample


def _ranked_cup_package(calendar_meta: dict[str, Any], *, edition_id: str = "bench-cup", size: int = 8) -> CanonicalPackageDocument:
    points = {"champion": 100, "finalist": 60, "semifinal": 30, "quarterfinal": 15}
    return CanonicalPackageDocument.model_validate(
        {
            "package_type": "Category",
            "package_id": f"{edition_id}-profile",
            "source_version": 1,
            "provenance": {"description": "Disposable benchmark tournament"},
            "explicit_scope": ["native_tour_edition"],
            "entities": [
                {
                    "source_entity_id": edition_id,
                    "entity_kind": "calendar_tournament_edition.v2",
                    "entity_schema_version": 2,
                    "scope": "native_tour_edition",
                    "payload": {
                        "schema_version": "calendar_tournament_edition.v2",
                        "simulation_seed": 891,
                        "edition_id": edition_id,
                        "name": "Benchmark Cup",
                        "week": {"calendar": calendar_meta, "season_index": 0, "week": 3},
                        "announcement_week": {"calendar": calendar_meta, "season_index": 0, "week": 2},
                        "start_slot": 1,
                        "main_entrant_count": size,
                        "ranked": True,
                        "validity_weeks": calendar_meta["weeks_per_year"],
                        "point_table": points,
                    },
                }
            ],
        }
    )


def _step(rt, action: str, command_id: str, *, edition_id: str | None = None, data: dict[str, Any] | None = None):
    cmd = CalendarTourCommand(
        action=action,
        command_id=command_id,
        edition_id=edition_id,
        expected_saved_head=rt.head_id,
        expected_checkpoint_fingerprint=rt.cp_fp,
        expected_tour_fingerprint=rt.tour_fingerprint,
        seed=231,
        operator_label="Bench",
        audit_reason="Portable archive benchmark",
        data=data or {},
    )
    preview = rt.preview_payload(cmd)
    return rt.execute(
        {
            "command": cmd.model_dump(mode="json"),
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
    )


def build_benchmark_career(
    directory: Path,
    *,
    seasons: int = 4,
    weeks_per_season: int = 6,
    population: int = 24,
) -> dict[str, Any]:
    """Create a realistic multi-season, multi-branch Gen II L5 career with played matches & closed seasons."""
    from beta_engine.experiment_gen2.portable.runtime_env import (
        configured_l5_verification_env,
    )

    with configured_l5_verification_env():
        return _build_benchmark_career_in_env(
            directory,
            seasons=seasons,
            weeks_per_season=weeks_per_season,
            population=population,
        )


def _play_opening_cup(rt, pkg: CanonicalPackageDocument, next_rev) -> str:
    # Play the opening eight-player cup with full rally logs.
    _step(rt, "create-edition", "b-sched", data=pkg.entities[0].payload)
    rt.save(next_rev("sched"))
    _step(rt, "transition", "b-s0-w2")
    w2_rev = rt.save(next_rev("s0-w2"))["revision_id"]
    _step(rt, "transition", "b-s0-w3")
    rt.save(next_rev("s0-w3"))

    # Pick 8 active published professionals deterministically
    latest_life = rt.lifecycle[max(rt.lifecycle)]
    active_ids = {p.player_id for p in latest_life.players if p.status == "active"}
    pros = sorted(r.player_id for r in rt.state.rankings[-1].rows if r.player_id in active_ids)[:8]
    if len(pros) != 8:
        raise RuntimeError(f"Expected 8 pros, got {len(pros)}")
    _step(rt, "submit", "b-sub", edition_id="bench-cup", data={"player_ids": pros})
    _step(rt, "approve", "b-app", edition_id="bench-cup")
    _step(rt, "draw", "b-draw", edition_id="bench-cup")
    rt.save(next_rev("draw"))

    for slot_idx in (1, 2, 3):
        _step(rt, "next-slot", f"b-play-s{slot_idx}")
        rt.save(next_rev(f"slot-{slot_idx}"))
    _step(rt, "confirm-result", "b-confirm", edition_id="bench-cup")
    rt.save(next_rev("confirm"))

    # Fork A right after the cup confirmation
    rt.fork("fork-alt-a", "bench-fork-a-root", display_name="Timeline 2")
    return w2_rev


def _complete_primary_seasons(rt, next_rev, seasons: int, weeks_per_season: int) -> int:
    for season_idx in range(seasons):
        start_week = 3 if season_idx == 0 else 1
        for wk in range(start_week + 1, weeks_per_season + 1):
            _step(rt, "transition", f"b-s{season_idx}-w{wk}")
            rt.save(next_rev(f"s{season_idx}-w{wk}"))
        _step(rt, "season-transition", f"b-roll-s{season_idx + 1}")
        roll_rev = rt.save(next_rev(f"roll-s{season_idx + 1}"))["revision_id"]
        if season_idx == 1:
            # Keep the one-week detour as Saved history before restoring the primary.
            rt.fork("fork-alt-b", "bench-fork-b-root", display_name="Timeline 3")
            _step(rt, "transition", "b-pre-restore-w2")
            rt.save(next_rev("pre-restore"))
            rt.restore(roll_rev, next_rev("restore"))
    position = rt.state.week
    if (position.season_index, position.week) != (seasons, 1):
        raise RuntimeError("Benchmark primary branch did not reach the requested season boundary")
    return position.season_index


def _advance_alternate_branches(store, run_id: str, primary: str, next_rev, weeks_per_season: int) -> None:
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    # Advance the first alternate branch and create its nested fork.
    with closing(L5Runtime.open(store, run_id, primary, pointer="fork-alt-a", semantic=True)) as rt:
        for wk in range(4, weeks_per_season + 1):
            _step(rt, "transition", f"fa-s0-w{wk}")
            rt.save(next_rev(f"fa-s0-w{wk}"))
        _step(rt, "season-transition", "fa-roll-s1")
        rt.save(next_rev("fa-roll-s1"))
        rt.fork("fork-alt-a2", "bench-fork-a2-root", display_name="Timeline 4")
        _step(rt, "transition", "fa-s1-w2")
        rt.save(next_rev("fa-s1-w2"))

    with closing(L5Runtime.open(store, run_id, primary, pointer="fork-alt-a2", semantic=True)) as rt:
        _step(rt, "transition", "fa2-s1-w2")
        rt.save(next_rev("fa2-s1-w2"))
        _step(rt, "transition", "fa2-s1-w3")
        rt.save(next_rev("fa2-s1-w3"))


def _build_benchmark_career_in_env(
    directory: Path,
    *,
    seasons: int = 4,
    weeks_per_season: int = 6,
    population: int = 24,
) -> dict[str, Any]:
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    if type(seasons) is not int or seasons < 1:
        raise ValueError("Benchmark requires at least one completed season")
    if type(weeks_per_season) is not int or weeks_per_season < 3:
        raise ValueError("Benchmark requires at least three weeks for its opening cup")
    clock = RunCalendar(
        weeks_per_year=weeks_per_season,
        season_start_year_week=2,
        start_year=2030,
        season_count=seasons + 1,
        schema_version="run_calendar.v1",
    )
    pkg = _ranked_cup_package(clock.to_metadata(), size=8)
    gen = RunCalendarInitialPoolPreviewRequest(world_package_id="official_fax_world", seed=802, target_pool_size=population)
    db_path = directory / "career.sqlite"
    prev = create(db_path, name="Portable Benchmark Career", clock=clock, generation=gen, edition_package=pkg)
    opening = create(
        db_path,
        name="Portable Benchmark Career",
        clock=clock,
        generation=gen,
        edition_package=pkg,
        confirmation=prev["preview_fingerprint"],
    )
    run_id = opening["run_id"]
    primary = opening["branch_id"]
    rev_counter = 0

    def next_rev(tag: str) -> str:
        nonlocal rev_counter
        rev_counter += 1
        return f"bench-rev-{rev_counter:04d}-{tag}"

    with closing(L5Store(db_path, run_id=run_id)) as store:
        with closing(L5Runtime.open(store, run_id, primary, semantic=True)) as rt:
            w2_rev = _play_opening_cup(rt, pkg, next_rev)
            completed = _complete_primary_seasons(rt, next_rev, seasons, weeks_per_season)

        _advance_alternate_branches(store, run_id, primary, next_rev, weeks_per_season)
        store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        store.db.execute("PRAGMA journal_mode=DELETE")

        rev_count = store.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()[0]
        blob_count = store.db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0]
        source_heads = {
            bid: [revision, root]
            for bid, revision, root in store.db.execute(
                "SELECT branch_id, head_revision_id, head_root FROM l5_branches"
            )
        }

    return {
        "db_path": db_path,
        "run_id": run_id,
        "primary_branch_id": primary,
        "w2_rev": w2_rev,
        "source_bytes": db_path.stat().st_size,
        "source_revisions": rev_count,
        "source_blobs": blob_count,
        "source_branches": len(source_heads),
        "source_heads": source_heads,
        "seasons_completed": completed,
    }


def _cold_open_subprocess(db_path: Path, run_id: str, branch_id: str) -> dict[str, Any]:
    proc = subprocess.run(
        [sys.executable, "-m", "tools.gen2_portable_cold_probe", str(db_path), run_id, branch_id],
        check=True, capture_output=True, text=True, timeout=120,
    )
    return json.loads(proc.stdout.strip())


def _top_hotspots(profile: cProfile.Profile, limit: int = 8) -> list[dict[str, Any]]:
    stats = pstats.Stats(profile).stats
    ranked = sorted(stats.items(), key=lambda kv: -kv[1][3])[:limit]
    return [
        {
            "func": f"{Path(fn).name}:{line}:{name}",
            "calls": ncalls,
            "tottime_ms": round(tt * 1000.0, 2),
            "cumtime_ms": round(ct * 1000.0, 2),
        }
        for (fn, line, name), (_cc, ncalls, tt, ct, _callers) in ranked
    ]


_BENCHMARK_FORMATS = {
    "full_run": FULL_ARCHIVE_FORMAT,
    "custom_branches": CUSTOM_ARCHIVE_FORMAT,
    "compact_snapshot": COMPACT_SNAPSHOT_FORMAT,
}


def _expected_branches(meta, scope_name):
    primary = meta["primary_branch_id"]
    parents = {primary: None, "fork-alt-a": primary, "fork-alt-a2": "fork-alt-a"}
    if meta["seasons_completed"] >= 2:
        parents["fork-alt-b"] = primary
    if parents.keys() != meta["source_heads"].keys():
        raise RuntimeError("Benchmark source is missing the requested branch topology")
    if scope_name == "full_run":
        return {bid: (parent, "included") for bid, parent in parents.items()}
    if scope_name == "custom_branches":
        return {primary: (None, "dependency"), "fork-alt-a": (primary, "dependency"),
                "fork-alt-a2": ("fork-alt-a", "selected")}
    return {primary: (None, "selected")}


def _require_source_heads(preview, sources, target, scope_name):
    heads = preview["expected_branch_heads"]
    if scope_name == "compact_snapshot":
        # The compact base has a new HEAD. Its origin, not that HEAD, identifies the input.
        origin = preview["compact_source"]
        if (not origin or preview["revision_count"] != 1 or origin["source_branch_id"] != target
                or [origin["source_revision_id"], origin["source_root"]] != sources[target]):
            raise RuntimeError("Benchmark compact origin differs from the source HEAD")
    elif scope_name == "full_run" and heads != sources:
        raise RuntimeError("Benchmark Full export differs from the source HEADs")
    elif scope_name == "custom_branches" and heads[target] != sources[target]:
        # A Custom archive may truncate ancestor branches to their required dependency tips.
        raise RuntimeError("Benchmark selected branch differs from the source HEAD")


def _require_archive_counts(data):
    for key in ("archive_size_bytes", "revision_count", "blob_count"):
        value = data.get(key)
        if type(value) is not int or value < (0 if key == "blob_count" else 1):
            raise RuntimeError(f"Benchmark archive has invalid {key}")


def _require_preview_scope(meta, scope_name, target_branch, preview):
    expected_format = _BENCHMARK_FORMATS[scope_name]
    if preview["format"] != expected_format or preview["scope"] != FORMAT_TO_SCOPE[expected_format]:
        raise RuntimeError("Benchmark preview has the wrong archive format or scope")
    _require_archive_counts(preview)
    primary = meta["primary_branch_id"]
    target = "fork-alt-a2" if scope_name == "custom_branches" else primary
    if target_branch != target or preview["primary_branch_id"] != primary or preview["run_id"] != meta["run_id"]:
        raise RuntimeError("Benchmark preview does not match the requested Run and branch")
    expected = _expected_branches(meta, scope_name)
    branches = preview["branches"]
    actual = {b["branch_id"]: (b["parent_branch_id"], b["role"]) for b in branches}
    if len(branches) != len(expected) or actual != expected:
        raise RuntimeError("Benchmark preview has the wrong branch topology")
    sources = meta["source_heads"]
    if preview["omitted_branch_ids"] != sorted(sources.keys() - expected.keys()):
        raise RuntimeError("Benchmark preview has the wrong omitted branches")
    heads = {b["branch_id"]: [b["head_revision_id"], b["head_root"]] for b in branches}
    if preview["expected_branch_heads"] != heads:
        raise RuntimeError("Benchmark preview has inconsistent branch HEADs")
    _require_source_heads(preview, sources, target, scope_name)


def _require_restored_scope(preview, receipt, target_branch: str, cold) -> None:
    """A timing belongs to the reviewed branch only if import and cold reopen agree."""
    _require_archive_counts(preview)
    _require_archive_counts(receipt)
    for key in ("run_id", "archive_digest", "archive_size_bytes", "primary_branch_id",
                "viewer_branch_id", "revision_count", "blob_count"):
        if key not in receipt or receipt[key] != preview[key]:
            raise RuntimeError(f"Benchmark import differs from preview for {key}")
    if receipt.get("mode") != "new":
        raise RuntimeError("Benchmark requires new import mode")
    if receipt.get("sporting_run_id") != preview.get("sporting_run_id", preview["run_id"]):
        raise RuntimeError("Benchmark import differs from preview for sporting_run_id")
    heads = preview["expected_branch_heads"]
    if sorted(receipt["restored_branch_ids"]) != sorted(heads):
        raise RuntimeError("Benchmark import differs from the reviewed branch set")
    if heads.get(target_branch) != [cold["head"], cold["head_root"]]:
        raise RuntimeError("Cold reopen differs from the reviewed branch HEAD")


def _heap_peak(operation, *args, **kwargs) -> int:
    if tracemalloc.is_tracing():
        raise RuntimeError("Benchmark requires exclusive ownership of tracemalloc")
    gc.collect()
    tracemalloc.start()
    try:
        operation(*args, **kwargs)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def _timed(operation, *args, **kwargs):
    # Collect outside the interval. Keep heap and cProfile probes on separate copies.
    gc.collect()
    start = sample()
    result = operation(*args, **kwargs)
    return result, elapsed(start, sample())


def _measure_scope(
    work_dir: Path,
    meta: dict[str, Any],
    *,
    scope_name: str,
    preview_fn,
    export_fn,
    target_branch: str,
    profile_ops: bool = False,
) -> dict[str, Any]:
    run_id: str = meta["run_id"]
    archive_path = work_dir / f"{scope_name}.sqg2"
    imported_path = work_dir / f"{scope_name}-imported.sqlite"

    # 1. Measure the clean operations separately from heap and cProfile runs.
    preview, preview_time = _timed(preview_fn)
    _require_preview_scope(meta, scope_name, target_branch, preview)
    (exported, _), export_time = _timed(export_fn, archive_path, preview)

    archive_bytes = archive_path.stat().st_size
    _require_archive_counts(exported)
    if exported != preview or archive_bytes != preview["archive_size_bytes"] or preview["run_id"] != run_id:
        raise RuntimeError("Benchmark export differs from the reviewed archive")
    del exported

    validated, validate_time = _timed(validate_archive_file, archive_path)
    _require_archive_counts(validated)
    if validated != preview:
        raise RuntimeError("Benchmark validation differs from the reviewed archive")
    del validated

    imp_receipt, import_time = _timed(
        import_standalone_archive, archive_path, imported_path, expected_archive_digest=preview["archive_digest"]
    )

    imported_bytes = imported_path.stat().st_size
    cold = _cold_open_subprocess(imported_path, run_id, target_branch)

    _require_restored_scope(preview, imp_receipt, target_branch, cold)

    # 2. Separate peak Python heap measurement (tracemalloc) on disposable paths.
    export_heap_peak = _heap_peak(export_fn, work_dir / f"{scope_name}-mem.sqg2", preview)
    import_heap_peak = _heap_peak(
        import_standalone_archive,
        archive_path,
        work_dir / f"{scope_name}-mem.sqlite",
        expected_archive_digest=preview["archive_digest"],
    )

    # 3. Optional cProfile hotspot capture (on separate disposable paths).
    hotspots = {}
    if profile_ops:
        with cProfile.Profile() as exp_prof:
            export_fn(work_dir / f"{scope_name}-prof.sqg2", preview)
        with cProfile.Profile() as imp_prof:
            import_standalone_archive(
                archive_path, work_dir / f"{scope_name}-prof.sqlite", expected_archive_digest=preview["archive_digest"]
            )

        hotspots["export_hotspots"] = _top_hotspots(exp_prof)
        hotspots["import_hotspots"] = _top_hotspots(imp_prof)

    return {
        "scope": scope_name,
        "format": preview["format"],
        "archive_digest": preview["archive_digest"],
        "archive_bytes": archive_bytes,
        "imported_sqlite_bytes": imported_bytes,
        "ratio_vs_source_sqlite": round(archive_bytes / meta["source_bytes"], 3),
        "revisions": preview["revision_count"],
        "blobs": preview["blob_count"],
        "branches": len(preview["branches"]),
        "preview_ms": round(preview_time["wall_ns"] / 1_000_000, 2),
        "export_ms": round(export_time["wall_ns"] / 1_000_000, 2),
        "validate_ms": round(validate_time["wall_ns"] / 1_000_000, 2),
        "import_ms": round(import_time["wall_ns"] / 1_000_000, 2),
        "archive_phases": {
            "preview": preview_time, "export": export_time, "validate": validate_time, "import": import_time,
        },
        "cold_open_ms": cold["cold_open_ms"],
        "cold_open_cpu_ms": cold["cold_open_cpu_ms"],
        "cold_open_phases": cold["cold_open_phases"],
        "verified_branch_id": target_branch,
        "verified_head": cold["head"],
        "verified_head_root": cold["head_root"],
        "export_heap_peak_kib": round(export_heap_peak / 1024.0, 1),
        "import_heap_peak_kib": round(import_heap_peak / 1024.0, 1),
        "child_cold_open_peak_rss_kib": cold["child_peak_rss_kib"],
        "est_export_temp_disk_bytes": archive_bytes,
        "est_import_temp_disk_bytes": imported_bytes,
        "restored_branch_ids": imp_receipt["restored_branch_ids"],
        **hotspots,
    }


def run_benchmark(*, seasons: int = 4, weeks_per_season: int = 6, population: int = 24) -> dict[str, Any]:
    if tracemalloc.is_tracing() or sys.getprofile() is not None:
        raise RuntimeError("Portable benchmark requires an uninstrumented process")
    with TemporaryDirectory(prefix="squash-gen2-portable-bench-") as tmp:
        root = Path(tmp)
        src_dir = root / "source"
        src_dir.mkdir()
        setup_start = sample()
        meta = build_benchmark_career(
            src_dir, seasons=seasons, weeks_per_season=weeks_per_season, population=population
        )
        setup_time = elapsed(setup_start, sample())
        db_path = meta["db_path"]
        primary = meta["primary_branch_id"]

        work = root / "work"
        work.mkdir()
        full_res = _measure_scope(
            work,
            meta,
            scope_name="full_run",
            preview_fn=lambda: preview_full_export(db_path),
            export_fn=lambda dst, p: export_full_archive(
                db_path,
                dst,
                expected_branch_heads=p["expected_branch_heads"],
                expected_archive_digest=p["archive_digest"],
            ),
            target_branch=primary,
            profile_ops=True,
        )
        custom_res = _measure_scope(
            work,
            meta,
            scope_name="custom_branches",
            preview_fn=lambda: preview_custom_export(db_path, selected_branch_ids=["fork-alt-a2"]),
            export_fn=lambda dst, p: export_custom_archive(
                db_path,
                dst,
                selected_branch_ids=["fork-alt-a2"],
                expected_branch_heads=p["expected_branch_heads"],
                expected_archive_digest=p["archive_digest"],
            ),
            target_branch="fork-alt-a2",
            profile_ops=False,
        )
        compact_res = _measure_scope(
            work,
            meta,
            scope_name="compact_snapshot",
            preview_fn=lambda: preview_compact_snapshot(db_path, branch_id=primary),
            export_fn=lambda dst, p: export_compact_snapshot(
                db_path,
                dst,
                branch_id=primary,
                expected_branch_heads=p["expected_branch_heads"],
                expected_archive_digest=p["archive_digest"],
            ),
            target_branch=primary,
            profile_ops=False,
        )

        # Clean up source explicitly to ensure isolated temp-dir footprint
        shutil.rmtree(src_dir)
        return {
            "schema_version": "gen2_portable_benchmark.v1",
            "career": {
                "seasons_completed": meta["seasons_completed"],
                "weeks_per_season": weeks_per_season,
                "population": population,
                "source_bytes": meta["source_bytes"],
                "source_revisions": meta["source_revisions"],
                "source_blobs": meta["source_blobs"],
                "source_branches": meta["source_branches"],
                "setup_ms": round(setup_time["wall_ns"] / 1_000_000, 2),
                "setup_cpu_ms": round(setup_time["cpu_ns"] / 1_000_000, 2),
            },
            "process_memory": {
                "current_rss_kib": current_rss_kib(),
                "peak_rss_kib": peak_rss_kib(),
            },
            "scopes": {
                "full_run": full_res,
                "custom_branches": custom_res,
                "compact_snapshot": compact_res,
            },
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Gen II Portable Archives (Full, Custom, Compact).")
    parser.add_argument("--seasons", type=int, default=4)
    parser.add_argument("--weeks", type=int, default=6)
    parser.add_argument("--population", type=int, default=24)
    args = parser.parse_args()
    report = run_benchmark(seasons=args.seasons, weeks_per_season=args.weeks, population=args.population)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
