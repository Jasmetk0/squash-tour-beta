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
import gc
import json
import os
import sqlite3
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING, Any

sys.path.extend(p for p in (str(Path(__file__).resolve().parents[1] / "src"),) if p not in sys.path)

from beta_engine.experiment_gen2.internal import configure_internal_runtime

from beta_engine.application.calendar_tour_contracts import (
    CalendarTourCommand,
    CalendarTourCommit,
)
from beta_engine.application.run_calendar_initial_pool_preview_service import (
    RunCalendarInitialPoolPreviewRequest,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.calendar_global_slots import slot_match_id
from beta_engine.experiment_gen2 import (
    held_weeks,
    native_entry_portfolio,
    native_finals_draw,
)
from beta_engine.experiment_gen2.native_fax_v03_season import (
    build_fax_v03_multi_season_portfolio_document,
    build_fax_v03_ordinary_portfolio_document,
    build_fax_v03_portfolio_document,
    load_fax_v03_design,
)
ROOT = Path(__file__).resolve().parents[1]

if TYPE_CHECKING:
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

if __package__:
    from .gen2_benchmark_memory import peak_rss_kib
else:
    from gen2_benchmark_memory import peak_rss_kib


def configure_benchmark_runtime() -> None:
    """Select the benchmark profile explicitly, before importing the L5 runtime.

    A real benchmark is process-scoped: use a fresh process, not a shared
    pytest collection or an already initialized incompatible engine.
    """
    # An explicit profile must fill its own writer mode, especially fast-verify.
    if os.environ.get("SQUASH_GEN2_PROFILE") in (None, "", "off"):
        os.environ.setdefault("SQUASH_GEN2_CPP_CANONICAL", "on")
    configure_internal_runtime()


def __getattr__(name: str):
    # Existing diagnostic readers use bench.L5Store / bench.L5Runtime after
    # explicitly selecting the runtime or completing a benchmark. Keep those
    # imports lazy; importing this helper must never configure the process.
    if name == "L5Store":
        from beta_engine.experiment_gen2.l5store import L5Store
        return L5Store
    if name == "L5Runtime":
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
        return L5Runtime
    raise AttributeError(name)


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


def _saved_finals_summary(rt: L5Runtime, *, spec=None) -> dict[str, Any] | None:
    """Read owned Finals evidence from the Saved ledger, even after prefix closing."""
    if rt.pending:
        raise ValueError("Benchmark counts require a fully Saved runtime")
    pilot = rt.native_qmain
    if spec is None:
        if pilot.finals_reservations:
            raise ValueError("Multi-season Finals summary requires its exact Edition reservation")
        spec = pilot.finals
    if spec is None:
        return None
    if pilot.finals_for(spec.edition_id) != spec:
        raise ValueError("Benchmark Finals summary requires an owned reservation")
    admission_id = native_entry_portfolio.key(spec.cutoff_week.ordinal, "finals-admission")
    row = native_entry_portfolio.receipt(rt, admission_id)
    authority = rt.history_edition(spec.edition_id)
    admission = native_finals_draw.read_admission(row, pilot, admission_id, spec=spec) if row else None
    drawn = authority is not None and authority.draw is not None
    confirmed = authority is not None and authority.result_confirmed
    if drawn and (admission is None or authority.finals_draw_evidence is None
                  or authority.finals_draw_evidence.admission_fingerprint != admission.fingerprint):
        raise ValueError("Saved Finals Draw differs from its owned admission")
    groups, knockout = (), ()
    played_groups, played_knockout = (), ()
    champion = None
    if drawn:
        groups = tuple(m.match_id for m in authority.draw.schedule.matches)
        knockout = tuple(slot_match_id(authority, i) for i in range(
            len(groups), len(groups) + spec.group_count * spec.advancing_per_group - 1,
        ))
        ids = (*groups, *knockout)
        if len(set(ids)) != len(ids):
            raise ValueError("Saved Finals topology has duplicate match identities")
        # Only actual accepted matches, not scheduled fixtures or walkovers.
        details = rt.match_details(ids)
        if len(details) != len(ids) or any(
            m is not None and m.match_id != mid for mid, m in zip(ids, details)
        ):
            raise ValueError("Saved Finals match evidence differs from its topology")
        played_groups = tuple(mid for mid, m in zip(groups, details[:len(groups)]) if m is not None)
        played_knockout = tuple(mid for mid, m in zip(knockout, details[len(groups):]) if m is not None)
        if details[-1] is not None:
            champion = details[-1].result.winner_player_id
    return {
        "edition_id": spec.edition_id,
        "status": ("confirmed" if confirmed else "draw_saved" if drawn else
                   "admission_saved" if admission else "planned" if authority else "reserved"),
        "drawn": drawn,
        "confirmed": confirmed,
        "admission_fingerprint": admission.fingerprint if admission else None,
        "source_saved_head": admission.source_saved_head if admission else None,
        "participant_count": len(admission.selection.participants) if admission else 0,
        "draw_fingerprint": authority.draw.fingerprint if drawn else None,
        "tournament_fingerprint": authority.tournament_fingerprint if authority else None,
        "group_match_count": len(played_groups),
        "knockout_match_count": len(played_knockout),
        "played_match_ids": [*played_groups, *played_knockout],
        "champion_player_id": champion,
    }


def _saved_counts(rt: L5Runtime) -> tuple[int, int, int]:
    """Closed authenticated prefix plus active window, without session totals."""
    if rt.pending:
        raise ValueError("Benchmark counts require a fully Saved runtime")
    closed_editions = rt.closed["tour.editions"].base
    closed_matches = held_weeks.played(rt)
    active_editions = rt.state.editions
    return (
        closed_editions + sum(a.draw is not None for a in active_editions),
        closed_editions + sum(a.result_confirmed for a in active_editions),
        closed_matches + len(rt.cp.played_continuations),
    )


def _finals_totals(finals_summary) -> tuple[int, int, int]:
    """Normalize legacy singleton or exact multi-Edition evidence, never double count."""
    rows = (finals_summary,) if isinstance(finals_summary, dict) else tuple(finals_summary or ())
    if len(rows) > 1:
        ids = [row["edition_id"] for row in rows]
        played = [mid for row in rows for mid in row["played_match_ids"]]
        if len(set(ids)) != len(ids) or len(set(played)) != len(played):
            raise ValueError("Duplicate Finals Edition or played-match identity")
        if any(len(row["played_match_ids"]) != row["group_match_count"] + row["knockout_match_count"]
               for row in rows):
            raise ValueError("Finals match counts differ from exact played identities")
    drawn = sum(int(row["drawn"]) for row in rows)
    confirmed = sum(int(row["confirmed"]) for row in rows)
    matches = sum(row["group_match_count"] + row["knockout_match_count"] for row in rows)
    if any((row["confirmed"] and not row["drawn"])
           or min(row["group_match_count"], row["knockout_match_count"]) < 0
           or (not row["drawn"] and (row["group_match_count"] or row["knockout_match_count"]))
           for row in rows):
        raise ValueError("Inconsistent Saved Finals counts")
    return drawn, confirmed, matches


def _saved_ordinary_counts(rt: L5Runtime, finals_summary=None) -> tuple[int, int, int]:
    drawn, confirmed, matches = _saved_counts(rt)
    finals_drawn, finals_confirmed, finals_matches = _finals_totals(finals_summary)
    drawn -= finals_drawn
    confirmed -= finals_confirmed
    matches -= finals_matches
    if not (0 <= confirmed <= drawn and matches >= 0):
        raise ValueError("Inconsistent Saved sporting counts")
    return drawn, confirmed, matches


def _sporting_counts(rt: L5Runtime, *, session_drawn: int, session_confirmed: int,
                     session_matches: int, insufficient: list[str],
                     finals_summary: dict[str, Any] | tuple[dict[str, Any], ...] | None) -> dict[str, Any]:
    drawn, confirmed, matches = _saved_ordinary_counts(rt, finals_summary)
    if not (0 <= session_drawn <= drawn and 0 <= session_confirmed <= confirmed
            and 0 <= session_matches <= matches):
        raise ValueError("Session telemetry exceeds the Saved sporting counts")
    finals_drawn, finals_confirmed, finals_matches = _finals_totals(finals_summary)
    return {
        "ordinary_editions_drawn": drawn,
        "ordinary_editions_confirmed": confirmed,
        "ordinary_matches_played": matches,
        "ordinary_editions_insufficient": insufficient,
        "session_ordinary_editions_drawn": session_drawn,
        "session_ordinary_editions_confirmed": session_confirmed,
        "session_ordinary_matches_played": session_matches,
        "finals_editions_drawn": finals_drawn,
        "finals_editions_confirmed": finals_confirmed,
        "finals_matches_played": finals_matches,
        "diagnostic_finals_matches_played_this_session": 0,
        "persisted_matches_played": matches + finals_matches,
        "total_matches_played": matches + finals_matches,
    }


def _check_frozen_configuration(rt, *, pilot, clock, players, seed, entry_result_format=None):
    if (not isinstance(rt.native_qmain, native_entry_portfolio.EntryPortfolio)
            or rt.native_qmain.fingerprint != pilot.fingerprint or rt.clock != clock
            or rt.world.world_package_id != "official_fax_world"
            or rt.world.entry_result_format != entry_result_format
            or rt.world.bootstrap_seed != seed or len(rt.world.players) != players):
        raise ValueError("Benchmark resume configuration differs from the frozen Saved career")
    if rt.pending:
        raise ValueError("Benchmark resume requires a clean Saved career")


def _played_slot_counts(inspection, result, finals_id):
    """Count only accepted played matches in this command's result."""
    rows = {r["match_id"]: r for r in inspection["matches"] if not r["completed"]}
    selected = result["match_ids"]
    walkovers = set(result["impact"].get("walkover_match_ids", ()))
    if (len(set(selected)) != len(selected) or set(selected) != set(rows)
            or not walkovers <= set(selected)):
        raise ValueError("Slot receipt differs from the benchmark's due matches")
    actual = [rows[mid] for mid in selected if mid not in walkovers]
    finals_ids = ({finals_id} if isinstance(finals_id, str)
                  else frozenset(finals_id or ()))
    finals = sum(row["edition_id"] in finals_ids for row in actual)
    return len(actual) - finals, finals


def _restore_on_copy(source_store, run_id, branch_id, final_head_id, final_head_root,
                     target_revision_id, revision_id):
    """Measure Restore without ever moving the retained reference career."""
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    with tempfile.TemporaryDirectory(prefix="fax-v03-restore-") as directory:
        copy_path = Path(directory) / "restore.sqlite"
        t_copy0 = time.perf_counter()
        with closing(sqlite3.connect(copy_path)) as destination:
            source_store.db.backup(destination)
        copy_s = time.perf_counter() - t_copy0
        with (closing(L5Store(copy_path, run_id=run_id)) as copy_store,
              closing(L5Runtime.open(copy_store, run_id, branch_id)) as copy_rt):
            if (copy_rt.head_id, copy_rt.head_root) != (final_head_id, final_head_root):
                raise ValueError("Restore copy does not have the measured final HEAD")
            target_root = dict(copy_rt.ancestors()).get(target_revision_id)
            if target_root is None:
                raise ValueError("Restore target is not a Saved ancestor")
            target = copy_store.read_header(run_id, target_revision_id, target_root)
            t_rest0 = time.perf_counter()
            copy_rt.restore(target_revision_id, revision_id,
                            previous_viewer_branch_id=branch_id,
                            restored_viewer_branch_id=branch_id)
            restore_s = time.perf_counter() - t_rest0
            if (copy_rt.head_id != revision_id or copy_rt.header["components"] != target["components"]):
                raise ValueError("Restore copy differs from the target Saved components")
            return {
                "scope": "isolated_sqlite_backup",
                "copy_s": round(copy_s, 4),
                "target_revision_id": target_revision_id,
                "target_root": target_root,
                "restored_head_id": copy_rt.head_id,
                "restored_head_root": copy_rt.head_root,
                "restore_s": round(restore_s, 4),
            }


def _verify_saved_recovery(db, run_id, branch_id, final_head_id, final_head_root,
                           target_revision_id, revision_id):
    """Audit the original and Restore its isolated copy in sequential scopes.

    Runtime.close() releases caches, but is not a destruction operation: the
    decoded state and history window are still reachable through the runtime.
    Do not hold the audited original while decoding the backup or its ancestor.
    The original connection remains open to guard its file, HEAD and version.
    """
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.ledger import G2ConflictError
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    expected = (final_head_id, final_head_root)
    t_reopen0 = time.perf_counter()
    with closing(L5Store(db, run_id=run_id)) as store:
        version = store.db.execute("PRAGMA data_version").fetchone()

        def require_source_unchanged():
            store.assert_same_file()
            if (tuple(store.branch_head(run_id, branch_id)) != expected
                    or store.db.execute("PRAGMA data_version").fetchone() != version):
                raise G2ConflictError("Measured benchmark source changed during recovery verification")

        with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
            cold_reopen_s = time.perf_counter() - t_reopen0
            if (rt.head_id, rt.head_root) != expected:
                raise G2ConflictError("Cold reopened benchmark differs from the measured Saved HEAD")
            t_aud0 = time.perf_counter()
            audit_checkpoint(store, run_id, rt.head_id, rt.head_root)
            audit_s = time.perf_counter() - t_aud0
            rt._check_head()
        del rt
        # The checkpoint hash callbacks and validation data can form cycles.
        # Release unreachable runtime graphs before the next semantic decode.
        gc.collect()
        require_source_unchanged()
        restore_check = None
        if target_revision_id is not None and target_revision_id != final_head_id:
            restore_check = _restore_on_copy(
                store, run_id, branch_id, final_head_id, final_head_root,
                target_revision_id, revision_id,
            )
            require_source_unchanged()
    return cold_reopen_s, audit_s, restore_check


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


def _season_session_metrics(weeks):
    """Report only work observed in this invocation, not lifetime season totals."""
    sums = {}
    time_fields = ("wall_s", "entry_s", "draw_s", "slot_s", "confirm_s", "transition_s")
    count_fields = ("entries", "draws", "slots", "matches", "confirmed",
                    "finals_admissions", "finals_draws", "finals_matches", "finals_confirmed")
    for week in weeks:
        season = week["season"]
        row = sums.setdefault(season, {
            "season_index": season, "first_ordinal": week["ordinal"], "last_ordinal": week["ordinal"],
            "observed_weeks": 0, **dict.fromkeys((*time_fields, *count_fields), 0),
        })
        row["last_ordinal"] = week["ordinal"]
        row["observed_weeks"] += 1
        for field in (*time_fields, *count_fields):
            row[field] += week[field]
    return [
        {**row, **{field: round(row[field], 4) for field in time_fields}}
        for _, row in sorted(sums.items())
    ]


def run_benchmark(
    *,
    players: int = 1040,
    sport_rng_v3: bool = False,
    cohort_target: int | None = None,
    seed: int = 2030001,
    start_year: int = 2030,
    target_ordinal: int | None = None,
    planned_seasons: int = 1,
    open_next_season: bool = False,
    chronological_closure: bool = False,
    db_path: Path | None = None,
    run_finals: bool = True,
    verify_reopen_restore: bool = True,
    verbose: bool = True,
    entry_result_format: str | None = None,
) -> dict[str, Any]:
    wall_start = time.perf_counter()
    cpu_start = time.process_time()
    if type(planned_seasons) is not int or not 1 <= planned_seasons <= 49:
        raise ValueError("Benchmark planned seasons must be in 1..49")
    options = dict(weekly_rng="sport-rng.v3", numerics="sport-math.v3.candidate.1") if sport_rng_v3 else {}
    if cohort_target is not None:
        if not sport_rng_v3:
            raise ValueError("A benchmark cohort requires --sport-rng-v3")
        options["cohort_target"] = cohort_target
    multi = planned_seasons > 1
    if not run_finals and (multi or chronological_closure):
        raise ValueError("Multi-season or chronological benchmark requires native Finals")
    design = load_fax_v03_design()
    if open_next_season and (multi or not run_finals or not sport_rng_v3):
        raise ValueError("Opening S2 requires one v3 season with Finals")
    # Reserve S2 on the original clock without adding another 76 editions.
    clock = RunCalendar.fax_default(start_year=start_year, season_count=planned_seasons + 1 + int(open_next_season))
    horizon = clock.weeks_per_year * (planned_seasons + 1)
    if target_ordinal is None:
        target_ordinal = horizon
    if type(target_ordinal) is not int or not 0 <= target_ordinal <= horizon:
        raise ValueError("Benchmark target ordinal is outside the configured Run")

    temp_ctx = tempfile.TemporaryDirectory(prefix="fax-v03-bench-") if db_path is None else None
    try:
        db = Path(temp_ctx.name) / "fax_v03_season.sqlite" if temp_ctx is not None else db_path
        meta_path = db.with_suffix(".meta.json")
        timers: dict[str, float] = {}

        t_create0 = time.perf_counter()
        created = _resume_metadata(db)
        # Rejected arguments and occupied/invalid paths must not mutate
        # process-wide settings. Configure only when actual work can begin,
        # before importing the environment-sensitive L2/L5 runtime.
        configure_benchmark_runtime()
        from beta_engine.experiment_gen2 import native_creation
        from beta_engine.experiment_gen2.l5store import L5Store
        from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

        if multi:
            doc = build_fax_v03_multi_season_portfolio_document(
                design, clock, first_season_index=1, season_count=planned_seasons)
        elif run_finals:
            doc = build_fax_v03_portfolio_document(
                design, clock, target_season_index=1, chronological_closure=chronological_closure)
        else:
            doc = build_fax_v03_ordinary_portfolio_document(design, clock, target_season_index=1)
        pilot = native_creation._read_edition_document(doc.entities, clock, doc.explicit_scope)
        if len(pilot.all_finals) != (planned_seasons if run_finals else 0):
            raise ValueError("Benchmark package does not own the requested Finals reservations")
        if (multi or chronological_closure) and not pilot.chronological_closure:
            raise ValueError("Benchmark package does not own chronological prefix closure")
        finals_ids = frozenset(spec.edition_id for spec in pilot.all_finals)
        if created is not None:
            create_s = 0.0
            if verbose:
                print(f"[resume] {db} run_id={created['run_id']}", flush=True)
        else:
            gen = RunCalendarInitialPoolPreviewRequest(
                world_package_id="official_fax_world",
                target_pool_size=players,
                seed=seed,
            )
            preview = native_creation.create(
                db, **options, name="FAX v0.3 Full Season Benchmark", clock=clock, generation=gen, edition_package=doc,
                entry_result_format=entry_result_format,
            )
            created = native_creation.create(
                db, **options, name="FAX v0.3 Full Season Benchmark", clock=clock, generation=gen, edition_package=doc,
                confirmation=preview["preview_fingerprint"], entry_result_format=entry_result_format,
            )
            # A competing or unrelated sidecar must not be overwritten either.
            with meta_path.open("x", encoding="utf-8") as destination:
                json.dump({"run_id": created["run_id"], "branch_id": created["branch_id"]}, destination)
            create_s = time.perf_counter() - t_create0
            if verbose:
                print(
                    f"[create] {players} players, {len(doc.entities)} owned editions in {create_s:.2f}s (run_id={created['run_id']})",
                    flush=True,
                )

        run_id = created["run_id"]
        branch_id = created["branch_id"]

        week_metrics: list[dict[str, Any]] = []
        editions_drawn = 0
        editions_insufficient: list[str] = []
        editions_confirmed = 0
        total_ordinary_matches = 0
        finals_summary: dict[str, Any] | tuple[dict[str, Any], ...] | None = None
        finals_wall_s = 0.0
        restore_check: dict[str, Any] | None = None

        with closing(L5Store(db, run_id=run_id)) as store:
            with closing(L5Runtime.open(store, run_id, branch_id)) as rt:
                if ((getattr(rt.world, "weekly_rng", None) == "sport-rng.v3") != sport_rng_v3
                        or getattr(rt.world, "numerics", None) != options.get("numerics")):
                    raise ValueError("Benchmark resume RNG or arithmetic differs from frozen career")
                if sport_rng_v3 and rt.summary["facts"]["native_creation"]["command"].get("cohort_target") != cohort_target:
                    raise ValueError("Benchmark cohort differs from frozen career")
                _check_frozen_configuration(rt, pilot=pilot, clock=clock, players=players, seed=seed,
                                            entry_result_format=entry_result_format)
                if rt.state.week.ordinal > target_ordinal:
                    raise ValueError("Benchmark target precedes the Saved career")
                rev_seq = int(rt.head_id.split("-")[-1]) if rt.head_id.startswith("rev-") else 0
                while rt.state.week.ordinal < target_ordinal:
                    w = rt.state.week
                    t_w0 = time.perf_counter()
                    w_entries = 0
                    w_draws = 0
                    w_slots = 0
                    w_matches = 0
                    w_confirmed = 0
                    w_finals_matches = 0
                    w_finals_draws = 0
                    w_finals_confirmed = 0
                    w_finals_admissions = 0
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
                        res = _exec_and_save(
                            rt, "next-slot", f"slot-o{w.ordinal}-s{ns['number']}-{rev_seq}",
                            save_id=f"rev-{rev_seq:06d}", timers=timers,
                        )
                        dt_slot = time.perf_counter() - t_step0
                        t_slot_s += dt_slot
                        w_slots += 1
                        n_m, n_f = _played_slot_counts(ns, res, finals_ids)
                        w_matches += n_m
                        w_finals_matches += n_f
                        total_ordinary_matches += n_m
                        # Do not attribute an entire shared ordinary/Finals slot
                        # to Finals; it remains included in the global slot timer.
                        if n_f and all(row["edition_id"] in finals_ids for row in ns["matches"] if not row["completed"]):
                            finals_wall_s += dt_slot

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
                            dt_confirm = time.perf_counter() - t_step0
                            t_confirm_s += dt_confirm
                            if ed_auth.edition.edition_id in finals_ids:
                                w_finals_confirmed += 1
                                finals_wall_s += dt_confirm
                            else:
                                w_confirmed += 1
                                editions_confirmed += 1

                    # 4. Week / Season transition (unless we reached the last week of the Run)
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
                        "finals_admissions": w_finals_admissions,
                        "finals_draws": w_finals_draws,
                        "finals_matches": w_finals_matches,
                        "finals_confirmed": w_finals_confirmed,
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

                    if w.ordinal + 1 == clock.weeks_per_year * clock.season_count:
                        break

                t_summary0 = time.perf_counter()
                final_head_id = rt.head_id
                final_head_root = rt.head_root
                final_week = rt.state.week.model_dump(mode="json")
                final_ranking = rt.ranking_at(rt.state.week.ordinal)
                final_ranking_fp = final_ranking.fingerprint if final_ranking is not None else None
                serial_stats = dict(store.serial_encoding_stats)
                l5_runtime_timings = dict(rt.timers)
                if multi:
                    finals_summary = tuple({
                        **_saved_finals_summary(rt, spec=spec), "season_index": spec.week.season_index,
                        "cutoff_week": spec.cutoff_week.model_dump(mode="json"),
                    } for spec in rt.native_qmain.all_finals)
                    latest_admitted = next((row for row in reversed(finals_summary) if row["source_saved_head"]), None)
                else:
                    finals_summary = _saved_finals_summary(rt)
                    latest_admitted = finals_summary
                pre_finals_rev_id = latest_admitted["source_saved_head"] if latest_admitted else None
                sporting_counts = _sporting_counts(
                    rt, session_drawn=editions_drawn, session_confirmed=editions_confirmed,
                    session_matches=total_ordinary_matches, insufficient=editions_insufficient,
                    finals_summary=finals_summary,
                )
                if multi:
                    # In v4 all session counters are explicit; archived totals
                    # come exclusively from authenticated Saved evidence.
                    sporting_counts["session_ordinary_editions_insufficient"] = sporting_counts.pop("ordinary_editions_insufficient")
                    for field, weekly in (
                        ("finals_editions_drawn", "finals_draws"),
                        ("finals_editions_confirmed", "finals_confirmed"),
                        ("finals_matches_played", "finals_matches"),
                    ):
                        observed = sum(row[weekly] for row in week_metrics)
                        if not 0 <= observed <= sporting_counts[field]:
                            raise ValueError("Session Finals telemetry exceeds the Saved sporting counts")
                        sporting_counts["session_" + field] = observed
                saved_summary_s = time.perf_counter() - t_summary0

            # SQLite sizes before & after WAL checkpoint
            wal_path = db.with_name(db.name + "-wal")
            db_bytes_before = _file_size(db)
            wal_bytes_before = _file_size(wal_path)
            t_chk0 = time.perf_counter()
            store.db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
            wal_checkpoint_s = time.perf_counter() - t_chk0
            db_bytes_after = _file_size(db)
            wal_bytes_after = _file_size(wal_path)

        # A with/closing block closes resources but leaves Python local names
        # bound. Drop the simulation state and last loop references now, before
        # decoding another copy of this potentially multi-gigabyte career.
        del rt, store
        res = ns = ed_auth = final_ranking = None

        # Cold reopen + audit_checkpoint + Restore verification
        cold_reopen_s = 0.0
        audit_s = 0.0
        if verify_reopen_restore:
            gc.collect()
            cold_reopen_s, audit_s, restore_check = _verify_saved_recovery(
                db, run_id, branch_id, final_head_id, final_head_root,
                pre_finals_rev_id, f"rev-restore-{rev_seq + 1:06d}",
            )
            if restore_check is not None and multi:
                restore_check["finals_edition_id"] = latest_admitted["edition_id"]

        total_wall_s = time.perf_counter() - wall_start
        total_cpu_s = time.process_time() - cpu_start
        peak_rss_kb = peak_rss_kib()

        s0_wall = sum(m["wall_s"] for m in week_metrics if m["season"] == 0)
        s1_wall = sum(m["wall_s"] for m in week_metrics if m["season"] == 1)

        finals_evidence = ({"finals_reservations": list(finals_summary)} if multi
                           else {"finals": finals_summary})
        report = {
            "schema_version": "fax_v03_multi_season_benchmark.v4" if multi else "fax_v03_full_season_benchmark.v3",
            "config": {
                "players": players,
                "seed": seed,
                "start_year": start_year,
                "weeks_per_season": clock.weeks_per_year,
                "offset": clock.season_start_year_week,
                "native_finals": run_finals,
                **({"planned_seasons": planned_seasons, "chronological_closure": True} if multi
                   else {"chronological_closure": True} if chronological_closure else {}),
                "portfolio_fingerprint": pilot.fingerprint,
                "owned_editions": len(doc.entities),
                **options,
                **({"open_next_season": True} if open_next_season else {}),
                "target_ordinal": target_ordinal,
                "cpp_canonical": os.environ.get("SQUASH_GEN2_CPP_CANONICAL"),
                "slot_workers_requested": os.environ.get("SQUASH_GEN2_SLOT_WORKERS", "1"),
            },
            "totals": {
                "total_wall_s": round(total_wall_s, 4),
                "total_cpu_s": round(total_cpu_s, 4),
                "create_s": round(create_s, 4),
                "season0_preseason_wall_s": round(s0_wall, 4),
                "season1_wall_s": round(s1_wall, 4),
                "finals_wall_s": round(finals_wall_s, 4),
                "finals_wall_scope": "admission_draw_finals_only_slots_confirm_excludes_shared_slots",
                "saved_summary_s": round(saved_summary_s, 4),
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
            **finals_evidence,
            **({"session_by_season": _season_session_metrics(week_metrics)} if multi else {}),
            "weeks": week_metrics,
        }
        report["saved_state_digest"] = canonical_hash({
            "final_head_root": final_head_root,
            "final_ranking_fingerprint": final_ranking_fp,
            "ordinary_editions_drawn": sporting_counts["ordinary_editions_drawn"],
            "ordinary_editions_confirmed": sporting_counts["ordinary_editions_confirmed"],
            "persisted_matches_played": sporting_counts["persisted_matches_played"],
            **finals_evidence,
        })
        # Diagnostic session digest; not a replay/segmentation equivalence witness.
        report["combined_digest"] = canonical_hash({
            "final_head_root": final_head_root,
            "final_ranking_fingerprint": final_ranking_fp,
            "sporting_counts": report["sporting_counts"],
            **finals_evidence,
        })
        return report
    finally:
        if temp_ctx is not None:
            temp_ctx.cleanup()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-target", type=int, help="Base annual target for reviewed future cohorts.")
    parser.add_argument("--sport-rng-v3", action="store_true", help="Opt into v3 and candidate arithmetic.")
    parser.add_argument("--players", type=int, default=1040)
    parser.add_argument("--seed", type=int, default=2030001)
    parser.add_argument("--start-year", type=int, default=2030)
    parser.add_argument("--target-ordinal", type=int, default=None,
                        help="Exclusive ordinal, defaulting to the end of the requested sporting seasons.")
    parser.add_argument("--open-next-season", action="store_true",
                        help="Reserve S2 and Save its first week after the single v3 season.")
    parser.add_argument("--planned-seasons", type=int, default=1,
                        help="Sporting seasons after the real preceding preseason, 1..49.")
    parser.add_argument("--chronological-closure", action="store_true",
                        help="Opt into chronological prefix closure for a new single-season native Finals career.")
    parser.add_argument("--experimental-entry-result", choices=("entry_portfolio_result.v2",), default=None,
                        help="Create the career with the experimental Entry result; resume needs the same value.")
    parser.add_argument("--db", type=Path, default=None)
    parser.add_argument("--no-finals", action="store_true",
                        help="Use the original ordinary-only package; cannot resume a native Finals career.")
    parser.add_argument("--no-reopen-check", action="store_true")
    parser.add_argument("--json-out", type=Path, default=None)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    if args.json_out is not None:
        _check_json_destination(args.json_out, args.db)

    report = run_benchmark(
        players=args.players,
        sport_rng_v3=args.sport_rng_v3,
        cohort_target=args.cohort_target,
        seed=args.seed,
        start_year=args.start_year,
        target_ordinal=args.target_ordinal,
        planned_seasons=args.planned_seasons,
        open_next_season=args.open_next_season,
        chronological_closure=args.chronological_closure,
        db_path=args.db,
        run_finals=not args.no_finals,
        verify_reopen_restore=not args.no_reopen_check,
        verbose=not args.quiet,
        entry_result_format=args.experimental_entry_result,
    )
    if args.json_out is not None:
        with args.json_out.open("x", encoding="utf-8") as destination:
            json.dump(report, destination, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "weeks"}, indent=2))


if __name__ == "__main__":
    main()
