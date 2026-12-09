#!/usr/bin/env python
"""EXPERIMENT — DO NOT MERGE. Gen II-L2 security / concurrency matrix.

  experiment_gen2_l2_security.py BASE OUT.json [--only NAME ...]

BASE is a Gen II-L2 store whose HEAD is a native Tour week (for example one
imported by ``experiment_gen2_season.py l2-replay``). It is never written:
every case works on its own copy. Crashes are real process deaths
(``os._exit`` inside a child process at a named Save/journal point) and the
race uses real concurrent processes on one SQLite file.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "scripts"))


def _open(path, *, semantic=False, recover=True):
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    return Runtime.open(L2Store(path), "run", "branch", semantic=semantic, recover=recover)


def request(rt, tag):
    """A real reviewed create-edition request for a future week of this HEAD."""
    from beta_engine.application.calendar_tour_service import CalendarTourCommand

    week = rt.cp.week.model_dump(mode="json")
    target = {**week, "week": min(week["week"] + 4, week["calendar"]["weeks_per_year"])}
    data = {
        "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 7000 + len(tag),
        "edition_id": f"sec-{tag}", "name": f"Security {tag}", "week": target,
        "announcement_week": {**target, "week": target["week"] - 1}, "start_slot": 1,
        "main_entrant_count": 4, "ranked": True, "validity_weeks": week["calendar"]["weeks_per_year"],
        "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
    }
    view = rt.tour_view()
    command = CalendarTourCommand.model_validate({
        "action": "create-edition", "command_id": f"sec-{tag}:create", "edition_id": None,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"], "seed": 231, "operator_label": "Admin",
        "audit_reason": "Reviewed actual configured native Tour operation", "data": data})
    preview = rt.preview(command)[0]
    return {"command": command.model_dump(mode="json"),
            "expected_preview_fingerprint": preview["preview_fingerprint"], "explicit_confirmation": True}


def head(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute(
            "SELECT head_revision_id, head_root FROM g2_branches WHERE run_id='run' AND branch_id='branch'").fetchone()
    finally:
        conn.close()


def revisions(path):
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT count(*) FROM g2_revisions").fetchone()[0]
    finally:
        conn.close()


def outcome(fn):
    try:
        value = fn()
        return {"result": "accepted", **({"value": value} if value is not None else {})}
    except BaseException as exc:  # noqa: BLE001 - the matrix records every rejection
        if isinstance(exc, KeyboardInterrupt):
            raise
        return {"result": "rejected", "error": f"{type(exc).__name__}: {str(exc)[:180]}"}


def cold_audit(path):
    """Complete cold open with the production sporting/Tour fold of HEAD."""
    rt = _open(path, semantic=True, recover=False)
    rt.close()
    return {"head": head(path)[0], "revisions": revisions(path)}


# ------------------------------------------------------------------ cases

def case_stale_handle_reload(path):
    """B holds no unsaved work while A saves: B's next step reloads B from the new HEAD."""
    a, b = _open(path), _open(path)
    a.execute(request(a, "a1"))
    a.save("sec-a1")
    before = b.store.counters.full_reverifications
    req = request(b, "b1")  # preview runs on B's stale state ...
    out = outcome(lambda: b.execute(req))  # ... execute re-reads the pointer first
    return {"b_execute": out, "b_reloaded": b.store.counters.full_reverifications > before,
            "b_head_now": b.head_id}


def case_stale_unsaved_conflict(path):
    """B has unsaved work when A saves: B's Save and further steps are refused."""
    a, b = _open(path), _open(path)
    b.execute(request(b, "b1"))
    a_out = outcome(lambda: (a.execute(request(a, "a1")), a.save("sec-a1"))[1]["revision_id"])
    b_save = outcome(lambda: b.save("sec-b1"))
    b_step = outcome(lambda: b.execute(request(b, "b2")))
    reopened = _open(path)
    return {"a_execute_save": a_out, "b_save": b_save, "b_next_step": b_step,
            "reopen_recovery": reopened.recovery, "head": head(path)[0]}


def case_file_replaced(path):
    rt = _open(path)
    copy = path + ".other"
    shutil.copyfile(path, copy)
    os.replace(copy, path)
    return {"execute_after_replace": outcome(lambda: rt.execute(request(rt, "r1")))}


def case_file_removed(path):
    rt = _open(path)
    os.rename(path, path + ".moved")
    return {"execute_after_remove": outcome(lambda: rt.execute(request(rt, "r1")))}


def _referenced_unchanged_blob(rt):
    """Digest of a referenced component that a create-edition does not rewrite."""
    content = rt.header["components"]["content"]
    for name in sorted(content):
        ref = content[name]
        if isinstance(ref, str) and "evidence" in name:
            return name, ref
    for name in sorted(content):
        if isinstance(content[name], str) and "tour" not in name and "submission" not in name:
            return name, content[name]
    raise RuntimeError("no plain unchanged component")


def case_sqlite_corrupts_unchanged_blob(path):
    """A foreign COMMIT rewrites bytes of a component the next Save re-references."""
    rt = _open(path)
    name, digest = _referenced_unchanged_blob(rt)
    conn = sqlite3.connect(path)
    body = conn.execute("SELECT body FROM g2_blobs WHERE digest=?", (digest,)).fetchone()[0]
    conn.execute("UPDATE g2_blobs SET body=? WHERE digest=?", (body.replace(b'"', b"'", 1), digest))
    conn.commit()
    conn.close()
    rt.execute(request(rt, "c1"))
    return {"component": name, "save": outcome(lambda: rt.save("sec-c1")), "head": head(path)[0]}


def case_raw_bytes_corrupt_unchanged_blob(path):
    """The same bytes changed in the FILE, not through SQLite (no change counter bump)."""
    rt = _open(path)
    name, digest = _referenced_unchanged_blob(rt)
    conn = sqlite3.connect(path)
    body = conn.execute("SELECT body FROM g2_blobs WHERE digest=?", (digest,)).fetchone()[0]
    conn.close()
    raw = bytearray(Path(path).read_bytes())
    needle = bytes(body[:64])
    hits, at = 0, raw.find(needle)
    while at >= 0:  # every copy in the file (live page, free pages, ...)
        raw[at + 10] ^= 0x01
        hits += 1
        at = raw.find(needle, at + 1)
    if not hits:
        return {"skipped": "component bytes not contiguous in the file"}
    with open(path, "r+b") as handle:  # in place: same inode, no SQLite involvement
        handle.write(raw)
    from beta_engine.experiment_gen2.l2 import L2Store

    fresh = L2Store(path)
    effective = outcome(lambda: fresh.fetch_blobs("run", [digest], {}) and None)
    fresh.close()
    rt.execute(request(rt, "c1"))
    save = outcome(lambda: rt.save("sec-c1"))
    return {"component": name, "copies_flipped": hits, "fresh_reader_sees_corruption": effective,
            "warm_save": save, "cold_audit_after": outcome(lambda: cold_audit(path))}


def case_old_entry_corrupted_warm(path):
    """K-3: an OLD ledger entry corrupted under a warm runtime."""
    rt = _open(path)
    conn = sqlite3.connect(path)
    link, body = conn.execute("SELECT link, body FROM g2_entries ORDER BY seq LIMIT 1").fetchone()
    conn.execute("UPDATE g2_entries SET body=? WHERE link=?", (body[:-2] + b" }", link))
    conn.commit()
    conn.close()
    rt.execute(request(rt, "o1"))
    return {"warm_save": outcome(lambda: rt.save("sec-o1")),
            "cold_open_integrity_only": outcome(lambda: _open(path, semantic=False, recover=False).head_id)}


def case_rollback_and_retry(path):
    rt = _open(path)
    rt.execute(request(rt, "rb1"))
    before = head(path)
    os.environ["G2_FAULT"] = "save_after_revision"
    try:
        failed = outcome(lambda: rt.save("sec-rb1"))
    finally:
        del os.environ["G2_FAULT"]
    unchanged = head(path) == before
    retry = outcome(lambda: rt.save("sec-rb1")["revision_id"])
    return {"faulted_save": failed, "head_unchanged_after_fault": unchanged, "retry": retry,
            "cold_audit": outcome(lambda: cold_audit(path))}


def _child_crash(path, point):
    rt = _open(path)
    req = request(rt, "k1")
    if point == "draft_before_commit":
        os.environ["G2_CRASH"] = point
        rt.execute(req)
    else:
        rt.execute(req)
        os.environ["G2_CRASH"] = point
        rt.save("sec-k1")
    print("no crash")


def case_crash(point):
    def run(path):
        before = head(path)
        proc = subprocess.run([sys.executable, __file__, "_crash", path, point], capture_output=True, text=True)
        after = head(path)
        rt = _open(path)
        recovery = rt.recovery
        saved = outcome(lambda: rt.save("sec-k1-recovered")["revision_id"]) if rt.pending else None
        return {"exit": proc.returncode, "head_unchanged": before == after, "recovery": recovery,
                "save_after_recovery": saved, "cold_audit": outcome(lambda: cold_audit(path))}
    return run


def _race_worker(path, worker, rounds, queue):
    from beta_engine.experiment_gen2.ledger import G2ConflictError

    stats = {"worker": worker, "saved": [], "conflicts": 0, "errors": []}
    rt = _open(path, recover=False)
    for index in range(rounds):
        tag = f"w{worker}r{index}"
        for attempt in range(20):
            try:
                rt.execute(request(rt, tag))
                rt.save(f"sec-{tag}")
                stats["saved"].append(tag)
                break
            except (G2ConflictError, sqlite3.OperationalError, sqlite3.IntegrityError, ValueError) as exc:
                if isinstance(exc, ValueError) and not isinstance(exc, G2ConflictError) \
                        and "review again" not in str(exc):
                    raise
                stats["conflicts"] += 1
                rt.close()
                time.sleep(0.01 * (attempt + 1))
                rt = _open(path, recover=False)
                rt.store.db.execute("DELETE FROM g2_drafts WHERE run_id='run' AND branch_id='branch' "
                                    "AND base_root != ?", (rt.head_root,))
            except BaseException as exc:  # noqa: BLE001
                stats["errors"].append(f"{type(exc).__name__}: {str(exc)[:160]}")
                break
    queue.put(stats)


def case_multiprocess_race(path, workers=3, rounds=5):
    start = revisions(path)
    ctx = mp.get_context("spawn")
    queue = ctx.Queue()
    procs = [ctx.Process(target=_race_worker, args=(path, w, rounds, queue)) for w in range(workers)]
    for proc in procs:
        proc.start()
    results = [queue.get(timeout=3600) for _ in procs]
    for proc in procs:
        proc.join()
    audit = outcome(lambda: cold_audit(path))
    rt = _open(path, recover=False)
    receipts = {r.command_id for r in rt.state.receipts}
    saved = [tag for r in results for tag in r["saved"]]
    return {"workers": results, "revisions_added": revisions(path) - start,
            "every_saved_command_in_head": all(f"sec-{t}:create" in receipts for t in saved),
            "saved_total": len(saved), "cold_audit": audit}


def case_forged_resigned_delta(path):
    """K-7: a fully re-signed forged sporting value (no key involved)."""
    from beta_engine.infrastructure.db.calendar_sporting_checkpoint import parse_checkpoint_json

    rt = _open(path)
    seq = rt.comp["calendar_player_sporting_checkpoint"]["seqs"][0]
    old = seq.texts[-1]
    marker = next(m for m in ('"current_form":', '"total_elapsed_seconds":', '"seed":') if m in old)
    at = old.index(marker) + len(marker)
    end = at
    while old[end] not in ",}":
        end += 1
    value = old[at:end]
    forged_text = old[:at] + (repr(float(value) + 0.001) if "." in value else str(int(value) + 1)) + old[end:]
    event_type = type(rt.cp.events[-1])
    forged_event = event_type.model_validate_json(forged_text)
    forged_cp = rt.cp.model_copy(update={"events": rt.cp.events[:-1] + (forged_event,)})
    forged_cp = parse_checkpoint_json(forged_cp.model_dump_json())
    tour = rt.state.model_copy(update={"checkpoint_fingerprint": forged_cp.fingerprint})
    with rt._step_scope():
        change = {"calendar_player_sporting_checkpoint": rt._checkpoint_value(forged_cp)}
        change["calendar_tour_authority"] = rt._tour_value(tour)
    rt.receipt_ids = dict(rt.receipt_ids)
    tour_with_last = tour
    rt._accept(tour_with_last, {}, change)
    rt.pending.append(({"forged": True}, change))
    rt.save("sec-forged")
    return {"integrity_only_open": outcome(lambda: _open(path, semantic=False, recover=False).head_id),
            "sporting_fold_open": outcome(lambda: _open(path, semantic=True, recover=False).head_id)}


def case_restore_then_continue(path):
    """Restore an authenticated ancestor, continue from it, Save, cold audit."""
    rt = _open(path, semantic=True)
    ancestors = [rid for rid, _, _ in rt.lineage.headers]
    target = ancestors[3]
    restored = rt.restore(target, "sec-restore", previous_viewer_branch_id="branch",
                          restored_viewer_branch_id="branch")
    same_as_target = rt.lineage.headers[0][2]["components"] == next(
        h for rid, _, h in rt.lineage.headers if rid == target)["components"]
    rt.execute(request(rt, "after-restore"))
    rt.save("sec-after-restore")
    foreign = outcome(lambda: rt.restore("not-an-ancestor", "sec-bad", previous_viewer_branch_id="branch",
                                         restored_viewer_branch_id="branch"))
    return {"restored": restored["revision_id"], "components_equal_target": same_as_target,
            "restore_non_ancestor": foreign, "cold_audit": outcome(lambda: cold_audit(path))}


def case_foreign_run(path):
    from beta_engine.experiment_gen2.l2 import L2Store
    from beta_engine.experiment_gen2.runtime_l4 import runtime_class

    Runtime = runtime_class()  # G2_L4=1 selects Gen II-L4

    return {"open_other_run": outcome(lambda: Runtime.open(L2Store(path), "other-run", "branch").head_id)}


CASES = {
    "stale_handle_reload": case_stale_handle_reload,
    "stale_unsaved_conflict": case_stale_unsaved_conflict,
    "file_replaced": case_file_replaced,
    "file_removed": case_file_removed,
    "sqlite_commit_corrupts_unchanged_blob": case_sqlite_corrupts_unchanged_blob,
    "raw_bytes_corrupt_unchanged_blob": case_raw_bytes_corrupt_unchanged_blob,
    "old_entry_corrupted_warm": case_old_entry_corrupted_warm,
    "rollback_and_retry": case_rollback_and_retry,
    "crash_draft_before_commit": case_crash("draft_before_commit"),
    "crash_save_after_entries": case_crash("save_after_entries"),
    "crash_save_after_revision": case_crash("save_after_revision"),
    "crash_save_before_commit": case_crash("save_before_commit"),
    "multiprocess_race": case_multiprocess_race,
    "forged_resigned_delta": case_forged_resigned_delta,
    "restore_then_continue": case_restore_then_continue,
    "foreign_run": case_foreign_run,
}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "_crash":
        _child_crash(sys.argv[2], sys.argv[3])
        return
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("out")
    parser.add_argument("--only", nargs="*")
    args = parser.parse_args()
    results = {}
    with tempfile.TemporaryDirectory(prefix="g2-sec-") as tmp:
        for name, fn in CASES.items():
            if args.only and name not in args.only:
                continue
            path = str(Path(tmp, name + ".l2"))
            shutil.copyfile(args.base, path)
            started = time.perf_counter()
            try:
                results[name] = fn(path)
            except BaseException as exc:  # noqa: BLE001 - harness failure is recorded, not hidden
                results[name] = {"harness_error": f"{type(exc).__name__}: {exc}",
                                 "trace": traceback.format_exc()[-1500:]}
            results[name]["seconds"] = round(time.perf_counter() - started, 2)
            print(name, json.dumps(results[name])[:400], flush=True)
    Path(args.out).write_text(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
