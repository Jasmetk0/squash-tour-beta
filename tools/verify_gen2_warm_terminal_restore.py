"""Actual warm Restore and re-play regression for the composed native flags.

Generate a private career, warm its canonical terminal projection at the
first suitable confirmation, restore the post-W1 ancestor IN THE SAME
runtime, reject a discarded old commit, execute/Save an authentic next
command, then cold resume through W5. Compare complete A/B identities.
This is correctness evidence, not a speed benchmark.
"""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from tools import bench_fax_v03_full_season as bench

ROOT = Path(__file__).resolve().parents[1]
FLAGS = ("SQUASH_GEN2_COMPLETED_RESULT_REUSE", "SQUASH_GEN2_CPP_WEEK_COMPOSITION")
PLAYERS, SEED, TARGET = 1040, 2030001, 66


class WarmRestoreFinished(Exception):
    """Stop only the private initial benchmark after the warm Restore test."""


def terminal_count(rt):
    values = rt._persist[1] if rt._persist is not None else {}
    return sum(k[0] == "canonical_slot_result" for k in values.get("composite", {}))


def child(output, db):
    bench.configure_benchmark_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.domain.tournaments.native_canonical_knockout import NativeCanonicalTournamentResult
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
    from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
    from beta_engine.application.calendar_tour_contracts import CalendarTourCommit

    original = bench._exec_and_save
    execute = L5Runtime.execute
    discard = L5Runtime._discard_retained_terminal_projections
    commands, continuation = [], []
    target = next_spec = last_request = None
    restore_runtime = None
    invalidation = []
    evidence = {}
    active = False
    enabled = tuple(os.environ.get(flag) == "1" for flag in FLAGS)
    if enabled[0] != enabled[1]:
        raise RuntimeError("Unexpected mixed flag configuration")

    def record(rt, ordinal, action, command_id, result):
        return (ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result))

    def capture_execute(rt, request, *, journal=True):
        nonlocal last_request
        if active and journal:
            last_request = deepcopy(request)
        return execute(rt, request, journal=journal)

    def capture_discard(rt):
        before = terminal_count(rt)
        discard(rt)
        if rt is restore_runtime:
            invalidation.append((before, terminal_count(rt)))

    def measure(rt, action, command_id, **kwargs):
        nonlocal active, target, next_spec, restore_runtime
        ordinal = rt.cp.week.ordinal
        assert not active
        if target is not None and next_spec is None:
            next_spec = (action, command_id, deepcopy(kwargs.get("data")), kwargs.get("edition_id"))
        active = True
        try:
            result = original(rt, action, command_id, **kwargs)
        finally:
            active = False
        commands.append(record(rt, ordinal, action, command_id, result))

        # W1 has fully ended; its Saved state is the start of sporting W2.
        if ordinal == 61 and action == "transition":
            target = commands[-1]
        if action != "confirm-result" or ordinal <= 61 or target is None or next_spec is None:
            return result
        # Prime the real selective terminal reader in the same live runtime.
        # This is not a fabricated memo entry and does not change sporting state.
        edition_id = kwargs.get("edition_id")
        with rt._step_scope():
            terminal = rt.cp.tournaments_for((edition_id,))
            if len(terminal) != 1 or not isinstance(terminal[0], NativeCanonicalTournamentResult):
                raise RuntimeError("Expected actual confirmed native canonical Edition")
        warm = terminal_count(rt)
        if bool(warm) != enabled[0]:
            raise RuntimeError("Warm terminal retention not exercised in the expected mode")
        if last_request is None:
            raise RuntimeError("Missing real discarded commit")
        old_head, old_root = rt.head_id, rt.head_root
        target_id, target_root = target[3], target[4]
        if dict(rt.ancestors()).get(target_id) != target_root:
            raise RuntimeError("Post-W1 target is not an authenticated Saved ancestor")
        target_header = rt.store.read_header(rt.run_id, target_id, target_root)
        next_number = int(old_head.split("-")[-1]) + 1
        restored_id = f"rev-restore-{next_number:06d}"
        restore_runtime = rt
        try:
            restored = rt.restore(target_id, restored_id, previous_viewer_branch_id=rt.branch_id,
                                  restored_viewer_branch_id=rt.branch_id)
        finally:
            restore_runtime = None
        if (rt.head_id != restored_id or rt.state.week.ordinal != 62
                or rt.header["components"] != target_header["components"]):
            raise RuntimeError("Warm Restore differs from exact post-W1 Saved components")
        if len(invalidation) != 1 or invalidation[0][1] != 0:
            raise RuntimeError("Restore did not explicitly clear prior terminal cache epoch")
        if enabled[0] and invalidation[0][0] <= 0:
            raise RuntimeError("Warm cache was absent at Restore invalidation boundary")

        snapshot = (rt.head_id, rt.head_root, rt.draft_version)
        # Re-submit the actual commit from discarded W3+ (not a synthetic
        # mock). It must not be accepted against the restored earlier head.
        if CalendarTourCommit.model_validate(last_request).command.expected_saved_head == rt.head_id:
            raise RuntimeError("Discarded commit is not actually stale")
        try:
            execute(rt, last_request)
        except G2IntegrityError:
            raise
        except (ValueError, G2ConflictError):
            pass
        else:
            raise RuntimeError("Discarded commit was accepted after Restore")
        if (rt.head_id, rt.head_root, rt.draft_version) != snapshot or rt.pending:
            raise RuntimeError("Rejected stale commit changed the restored branch")
        if tuple(rt.store.branch_head(rt.run_id, rt.pointer_id)) != snapshot[:2]:
            raise RuntimeError("Rejected stale commit changed the persisted branch pointer")

        # Execute the actual next command that was observed after the target
        # boundary in the original career, rebinding it through normal Preview.
        next_action, next_command, next_data, next_edition = next_spec
        replayed = original(rt, next_action, next_command, data=next_data, edition_id=next_edition,
                            save_id=f"rev-{next_number+1:06d}", timers={})
        continuation.append(record(rt, 62, next_action, next_command, replayed))
        if rt.pending or rt.head_id != f"rev-{next_number+1:06d}":
            raise RuntimeError("Continuation was not actually Saved in the warm runtime")
        evidence.update(target_id=target_id, target_root=target_root,
                        discarded_head=old_head, discarded_root=old_root,
                        restored=restored, stale_commit_rejected=True,
                        warm_cache_before=warm, invalidation=invalidation)
        raise WarmRestoreFinished()

    with patch.object(bench, "_exec_and_save", measure), \
         patch.object(L5Runtime, "execute", capture_execute), \
         patch.object(L5Runtime, "_discard_retained_terminal_projections", capture_discard):
        try:
            bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                target_ordinal=TARGET, db_path=db, verbose=False,
                                verify_reopen_restore=False)
        except WarmRestoreFinished:
            pass
        else:
            raise RuntimeError("No suitable real warm Restore was exercised")

    def measured_continuation(rt, action, command_id, **kwargs):
        ordinal = rt.cp.week.ordinal
        result = original(rt, action, command_id, **kwargs)
        continuation.append(record(rt, ordinal, action, command_id, result))
        return result

    # Restart from the newly Saved continuation; the initial career and
    # restored continuation are private and this is the same database.
    with patch.object(bench, "_exec_and_save", measured_continuation):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=2,
                                     target_ordinal=TARGET, db_path=db, verbose=False,
                                     verify_reopen_restore=True)
    if not continuation or report["sporting_counts"]["total_matches_played"] <= 0:
        raise RuntimeError("Restored career did not continue into actual matches")
    if report["totals"]["cold_reopen_s"] <= 0 or report["totals"]["audit_checkpoint_s"] <= 0:
        raise RuntimeError("Restored continuation lacks cold reopen/audit coverage")
    final_week = report["integrity"]["final_week"]
    if (final_week["season_index"], final_week["week"]) != (1, 6):
        raise RuntimeError("Restored continuation did not reach the exact post-W5 boundary")
    if not report["serialization"].get("calls") or report["serialization"].get("fallback", 0):
        raise RuntimeError("Restored continuation lacks compiled encoding evidence")
    mode_info = {k:evidence.pop(k) for k in ("warm_cache_before", "invalidation")}
    output.write_text(json.dumps(dict(
        identity=dict(initial=commands, restoration=evidence, continued=continuation,
                      final=report["integrity"], counts=report["sporting_counts"],
                      saved_digest=report["saved_state_digest"]),
        metrics=dict(mode_info, enabled=enabled[0], initial_commands=len(commands),
                     continued_commands=len(continuation), match_count=report["sporting_counts"]["total_matches_played"],
                     cold_reopen_s=report["totals"]["cold_reopen_s"], audit_checkpoint_s=report["totals"]["audit_checkpoint_s"])
    )), encoding="utf-8")


def leg(label, enabled):
    env = os.environ.copy()
    for flag in FLAGS:
        env[flag] = "1" if enabled else "0"
    env["SQUASH_GEN2_CPP_CANONICAL"] = "on"
    print(f"Starting warm Restore {label}", flush=True)
    with tempfile.TemporaryDirectory(prefix="gen2-warm-restore-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        folder = Path(tmp)
        raw, db, log = folder/"private.json", folder/"career.sqlite", folder/"private.log"
        with log.open("x", encoding="utf-8") as stream:
            proc = subprocess.run([sys.executable, "-m", "tools.verify_gen2_warm_terminal_restore",
                                   "child", str(raw), str(db)], cwd=ROOT, env=env, stdout=stream,
                                  stderr=subprocess.STDOUT, timeout=45*60, check=False)
        if proc.returncode:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            kind = lines[-1].split(":", 1)[0] if lines else ""
            raise RuntimeError(f"Warm Restore {label} failed, exit={proc.returncode}, type={kind if kind.isidentifier() else 'unknown'}")
        data = json.loads(raw.read_text(encoding="utf-8"))
    data["metrics"]["label"] = label
    print("WARM_RESTORE_LEG " + json.dumps(data["metrics"], sort_keys=True), flush=True)
    return data


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]), Path(sys.argv[3]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expected-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if actual != args.expected_sha:
        raise RuntimeError("Unexpected warm Restore source revision")
    a, b = leg("A", False), leg("B", True)
    if a["identity"] != b["identity"]:
        raise RuntimeError("Exact warm Restore and continued Saved/result parity failed")
    report = dict(status="exact_warm_restore_and_continuation", tested_sha=actual,
                  exact_discarded_commit_rejection=True, exact_saved_result_parity=True,
                  legs=[a["metrics"], b["metrics"]], interpretation="Correctness regression, not a performance comparison.")
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("WARM_RESTORE_RESULT " + json.dumps(report, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
