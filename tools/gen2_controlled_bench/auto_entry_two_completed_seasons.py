"""Local-only native automatic Q/Main proof for two completed W52 seasons."""

from __future__ import annotations

import argparse
import json
import math
import os
import resource
import shutil
import subprocess
import tempfile
import time
from dataclasses import asdict
from pathlib import Path

from tests.support.gen2_native_qmain import same_sporting_state

from .auto_entry_capacity import AdmissionStopped, CapacityGate, MIB, deadline_arg, live_clean_record
from .auto_entry_full_season import ConcreteCutoffProof, live_rows
from .auto_entry_portfolio_fixture import EditionCase, signed_outcomes
from .auto_entry_portfolio_scale import create_portfolio
from .auto_entry_resources import observe
from .auto_entry_scale import checkpoint, digest, replay

WIDTH = 52
HORIZON = 3
CONCRETE = "concrete-same-venue-slots.v1"


PLANS = {8: (9, 52), 16: (9, 23, 41, 52), 24: (9, 16, 23, 30, 41, 52)}


def cases(total_editions=8):
    return tuple(
        EditionCase(f"synthetic-two-seasons-{season + 1}-{week:02d}-{side}", main, week,
                    seed=891 + season * 2 * len(PLANS[total_editions]) + index * 2 + side, first_slot=1 + side * 4,
                    main_open=week - 6 + side, draw_week=week - 2 + side, season_index=season)
        for season in range(2)
        for index, week in enumerate(PLANS[total_editions])
        for side, main in enumerate((8, 4) if index % 2 == 0 else (4, 8))
    )


def position(view):
    week = view["state"]["week"]
    return week["season_index"], week["week"]


def only_editions(plans, week=None):
    return {case.edition_id for case in plans if week is None or case.play_week == week}


def compact_edition_evidence(view, ids):
    """Retain only independently immutable, exact JSON evidence for selected Editions."""
    return tuple((eid, json.dumps(view["edition_evidence"][eid], sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=False).encode()) for eid in sorted(ids))


def tournament_projection(view, plans, proof):
    ids = only_editions(plans)
    assert proof.retry_checked and proof.public == ids and proof.adopted.keys() == ids
    evidence = {eid: view["edition_evidence"][eid] for eid in ids}
    awards = {(row["player_id"], eid): (row["qualification_points"], row["main_points"])
              for eid, edition in evidence.items() for row in edition["results"]}
    signed_contributions = {
        (pid, item["edition_id"]): (item["qualification_points"], item["main_points"])
        for pid, items in view["contributions"].items() for item in items if item["edition_id"] in ids
    }
    assert signed_contributions == awards
    for eid, edition in evidence.items():
        assert {row["player_id"] for row in edition["results"]} == proof.adopted[eid]
    live = {(row["player_id"], item["edition_id"]): (item["qualification_points"], item["main_points"])
            for row in view["state"]["rankings"][-1]["rows"] for item in row["counted_results"]
            if item["edition_id"] in ids}
    retired = {p["player_id"] for p in view["players"] if p["status"] == "retired"}
    return {**signed_outcomes(plans, evidence, live, retired=retired), **proof.verify_complete(),
            "retired": len(retired), "active_awards": len(live),
            "historical_awards_excluded_for_retirees": len(awards) - len(live)}


class GuardedCutoffProof(ConcreteCutoffProof):
    def __init__(self, *args, gate, career, **kwargs):
        super().__init__(*args, **kwargs)
        self.gate, self.career = gate, career

    def _require(self, saved, phase):
        if self.gate is not None:
            if not saved.get("saved") or not saved.get("saved_head_revision_id"):
                raise ValueError("Endurance can only admit work from a clean Saved view")
            self.gate.require(phase, lambda: live_clean_record(self.career, saved))

    def review(self, tour, saved, action, command_id, **kwargs):
        self._require(saved, "before_preview")
        return super().review(tour, saved, action, command_id, **kwargs)

    def execute(self, tour, saved, reviewed):
        self._require(saved, "before_execute")
        return super().execute(tour, saved, reviewed)


def retain_clean(career, saved, output, reserve, emit):
    if output is None:
        return
    stat = os.statvfs(output)
    if stat.f_bavail * stat.f_frsize < reserve + saved["sqlite_bytes"]:
        emit("retention_skipped", reason="reserve_after_copy_not_available", head=saved["head"])
        return
    wal = career.database.with_name(career.database.name + "-wal")
    if wal.exists() and wal.stat().st_size:
        emit("retention_skipped", reason="wal_not_empty", head=saved["head"])
        return
    staging = output / "latest.staging"
    try:
        with staging.open("xb") as target, career.database.open("rb") as source:
            shutil.copyfileobj(source, target, 1024 * 1024)
            target.flush()
            os.fsync(target.fileno())
        if digest(staging) != saved["sqlite_sha256"]:
            emit("retention_skipped", reason="sqlite_fingerprint_changed", head=saved["head"])
            return
        staging.chmod(0o400)
        staging.replace(output / "latest.sqlite")
        emit("retained_clean_checkpoint", **saved)
    except OSError:
        emit("retention_skipped", reason="retain_io_failed", head=saved["head"])
    finally:
        staging.unlink(missing_ok=True)


def prove(directory, players, emit, *, total_editions=8, gate=None, retained=None, replay_timeout=600,
          startup_memory=None, startup_disk=None):
    plans = cases(total_editions)
    if gate:
        gate.require("before_creation", starting_memory=startup_memory, starting_disk=startup_disk)
    career = create_portfolio(directory, players, plans, availability_policy=CONCRETE, seasons=HORIZON)
    try:
        run_owned(career, players, plans, emit, gate=gate, retained=retained, replay_timeout=replay_timeout)
    except AdmissionStopped:
        final = checkpoint(career)
        retain_clean(career, final, retained, gate.disk, emit)
        emit("stopped_with_clean_saved", **final)
        raise


def run_owned(career, players, plans, emit, *, gate=None, retained=None, replay_timeout=600, resumed_w52=None, resumed_w10=None, resumed_w18=None):
    initial = checkpoint(career)
    assert sum(x is not None for x in (resumed_w52, resumed_w10, resumed_w18)) <= 1
    resume_second = resumed_w10 or resumed_w18
    start_week = 18 if resumed_w18 is not None else 10
    completed_weeks = (9, 16) if start_week == 18 else (9,)
    prefix = resumed_w52 or resume_second
    if prefix is not None:
        assert initial == prefix[0]
    emit("created" if prefix is None else "resumed_clean_copy", players=players,
         installed_editions=len(plans), horizon=HORIZON, **initial)
    verified = initial

    def boundary(phase):
        if gate is not None:
            gate.require(phase, lambda: verified)

    def record(*, keep=False):
        stored = checkpoint(career)
        if keep:
            retain_clean(career, stored, retained, gate.disk if gate else 0, emit)
        return stored

    all_ids = set()
    first_sport = None
    resumed_sport = ()
    previously = ()
    if resume_second is not None:
        previously = tuple(case for case in plans if case.season_index == 0)
        all_ids = only_editions(previously)
        boundary(f"before_pinned_w{start_week}_open")
        with career.serve() as tour:
            first = tour.view()
            assert first["saved"] and position(first) == (1, start_week)
            assert first["saved_completed_seasons"] == [0]
            local = live_clean_record(career, first)
            assert all(local[key] == initial[key] for key in ("head", "root", "revisions"))
            assert first["edition_evidence"].keys() == all_ids | set().union(*(only_editions(plans, w) for w in completed_weeks))
            first_sport = compact_edition_evidence(first, all_ids)
            if resumed_w18 is not None:
                s2_prefix = set(first["edition_evidence"]) - all_ids
                resumed_sport = compact_edition_evidence(first, s2_prefix)
            counted = {eid for _, eid in live_rows(first)}
            assert not only_editions(previously, 9) & counted
            assert only_editions(previously, WIDTH) <= counted
        del first
        emit(f"pinned_w{start_week}_expiry_reopened", **initial)
    for season in range(1 if resume_second is not None else 0, 2):
        owned = tuple(case for case in plans if case.season_index == season)
        finals = only_editions(owned, WIDTH)
        resume = resumed_w52 is not None and season == 0
        proof = resumed_w52[1] if resume else GuardedCutoffProof(owned, gate=gate, career=career,
                                    reuse_saved_view=True, season_index=season,
                                    week_offset=season * WIDTH,
                                    first_retry_stage="schedule" if not season else "decide")
        if resume_second is not None:
            proof = resume_second[1]
        targets = (24, 35, WIDTH) if resume_second is not None else (5, 10, 24, 35, WIDTH)
        for target in (() if resume else targets):
            boundary("before_restart_window")
            with career.serve() as tour:
                arrived = proof.drive(tour, target)
                assert position(arrived) == (season, target)
                if season == 1 and target == 10:
                    first_w9 = only_editions(previously, 9)
                    first_w52 = only_editions(previously, WIDTH)
                    counted = {x[1] for x in live_rows(arrived)}
                    assert not (first_w9 & counted) and first_w52 <= counted
                    assert first_w9 <= arrived["edition_evidence"].keys()
                    assert only_editions(owned, 9) <= counted
                    emit("previous_w9_expired_w52_still_counted", season=2, week=10,
                         expired=len(first_w9), retained_later=len(first_w52))
            if resume_second is not None:
                del arrived
            verified = record(keep=season == 1 and target == 10)
            emit("week_saved", season=season + 1, week=target, actions=dict(proof.actions), **verified)
        boundary("before_w52_play")
        with career.serve() as tour:
            if resume:
                started = time.monotonic()
                try:
                    first = tour.view()
                except (OSError, TimeoutError):
                    emit("resumed_first_full_get_unavailable", observed_s=round(time.monotonic() - started, 3),
                         http_transport_s=120)
                    raise
                first_wall = round(time.monotonic() - started, 3)
                assert position(first) == (0, WIDTH) and first["saved"] and first["next_slot"]["number"] == 1
                assert first["saved_completed_seasons"] == []
                local = live_clean_record(career, first)
                assert local["head"] == initial["head"] and local["root"] == initial["root"]
                emit("resumed_first_full_get_verified", first_full_get_s=first_wall, **local)
            ready = proof.drive(tour, WIDTH, close_target=True)
            assert position(ready) == (season, WIDTH) and ready["saved"]
            assert ready["saved_completed_seasons"] == list(range(season))
            assert not ready["next_slot"] and not ready["season_transition_blockers"]
            copy = {eid: ready["edition_evidence"][eid] for eid in finals}
            assert sum(len(x["matches"]) for x in copy.values()) == 15
            assert not finals & {x[1] for x in live_rows(ready)}
        stored = verified = record(keep=True)
        emit("w52_played_saved", season=season + 1, final_matches=15, **stored)
        boundary("before_season_rollover")
        with career.serve() as tour:
            before = tour.view()
            assert before["saved_head_revision_id"] == stored["head"]
            same_sporting_state(before, ready)
            proof.step(tour, before, "season-transition", f"two-completed-seasons-close-s{season + 1}")
            after = tour.save()
            assert position(after) == (season + 1, 1)
            assert after["saved_completed_seasons"] == list(range(season + 1))
            assert set(p["player_id"] for p in after["players"]) == set(p["player_id"] for p in before["players"])
            assert len(after["players"]) == players and all(after["edition_evidence"][eid] == copy[eid] for eid in finals)
            assert finals <= {x[1] for x in live_rows(after)}
        verified = record(keep=True)
        boundary("before_cold_verification")
        start = time.monotonic()
        with career.serve() as tour:
            cold = tour.view()
            assert cold["saved"] and cold["saved_head_revision_id"] == after["saved_head_revision_id"]
            assert cold["saved_completed_seasons"] == list(range(season + 1))
            same_sporting_state(cold, after)
        all_ids |= only_editions(owned)
        assert cold["edition_evidence"].keys() == all_ids
        if season == 0:
            first_sport = compact_edition_evidence(cold, only_editions(owned))
            previously = owned
        else:
            assert compact_edition_evidence(cold, (eid for eid, _ in first_sport)) == first_sport
            assert compact_edition_evidence(cold, (eid for eid, _ in resumed_sport)) == resumed_sport
            assert not all_ids.difference(only_editions(owned)) & {x[1] for x in live_rows(cold)}
        emit("next_season_exact_cold", closed_seasons=cold["saved_completed_seasons"],
             season=season + 2, week=1, cold_wall_s=round(time.monotonic() - start, 3),
             current_season_sport=tournament_projection(cold, owned, proof), **verified)
    if replay_timeout is not None:
        boundary("before_independent_replay")
        emit("independent_replay", **replay(career, verified, timeout=replay_timeout))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--players", type=int, choices=(128, 256, 1000), default=128)
    parser.add_argument("--editions", type=int, choices=tuple(PLANS), default=8)
    parser.add_argument("--deadline", type=deadline_arg)
    parser.add_argument("--min-memory-mib", type=int)
    parser.add_argument("--min-free-mib", type=int)
    parser.add_argument("--startup-min-memory-mib", type=int)
    parser.add_argument("--startup-min-free-mib", type=int)
    parser.add_argument("--pause-max-s", type=float, default=0)
    parser.add_argument("--replay-timeout-s", type=int, default=600)
    parser.add_argument("--rolling-dir", type=Path)
    parser.add_argument("--progress", type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence verification needs Python assertions")
    wants_capacity = any(x is not None for x in (args.deadline, args.min_memory_mib, args.min_free_mib,
                                                    args.startup_min_memory_mib, args.startup_min_free_mib))
    if ((wants_capacity or args.players == 1000 or args.rolling_dir)
            and not (args.deadline and (args.min_memory_mib or 0) > 0 and (args.min_free_mib or 0) > 0)):
        parser.error("Supply deadline and positive memory/filesystem reserves for a guarded run")
    if any(value is not None and value < floor for value, floor in (
            (args.startup_min_memory_mib, args.min_memory_mib or 0),
            (args.startup_min_free_mib, args.min_free_mib or 0))):
        parser.error("Bootstrap reserves cannot be lower than the corresponding active reserves")
    if not math.isfinite(args.pause_max_s) or args.pause_max_s < 0 or not 1 <= args.replay_timeout_s <= 2400:
        parser.error("Bad diagnostic pause or replay observer deadline")
    with args.progress.open("x", encoding="utf-8") as output:
        directory = Path(tempfile.mkdtemp(prefix="generated-auto-two-complete-seasons-"))
        print(directory, flush=True)
        started = time.monotonic()

        def emit(stage, **fields):
            print(json.dumps({"stage": stage, "elapsed_s": round(time.monotonic() - started, 3),
                              **fields}, sort_keys=True), file=output, flush=True)

        emit("workspace_generated", source=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip())
        if args.rolling_dir:
            args.rolling_dir.mkdir(mode=0o700, exist_ok=False)
            if args.rolling_dir.stat().st_dev != directory.stat().st_dev:
                parser.error("Rolling witness and synthetic trial must share the same temporary filesystem")
        gate = CapacityGate(directory, memory=args.min_memory_mib * MIB, disk=args.min_free_mib * MIB,
                            deadline=args.deadline, emit=emit, wait_seconds=args.pause_max_s) if wants_capacity else None
        stopped = False
        with observe(directory / "career.sqlite") as peaks:
            try:
                prove(directory, args.players, emit, total_editions=args.editions, gate=gate,
                      retained=args.rolling_dir, replay_timeout=args.replay_timeout_s,
                      startup_memory=args.startup_min_memory_mib * MIB if args.startup_min_memory_mib else None,
                      startup_disk=args.startup_min_free_mib * MIB if args.startup_min_free_mib else None)
            except AdmissionStopped:
                stopped = True
        child = resource.getrusage(resource.RUSAGE_CHILDREN)
        emit("stopped" if stopped else "finished", child_cpu_s=round(child.ru_utime + child.ru_stime, 3),
             child_peak_rss_kib=child.ru_maxrss, **asdict(peaks))
        return 75 if stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
