"""Overnight FAX measurements. Only aggregates leave disposable generated careers."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

FLAGS = ("SQUASH_GEN2_COMPLETED_RESULT_REUSE", "SQUASH_GEN2_CPP_WEEK_COMPOSITION",
         "SQUASH_GEN2_ENTRY_EVIDENCE_REUSE", "SQUASH_GEN2_PREPARED_APPLICATION_REUSE",
         "SQUASH_GEN2_SHARED_FIELD_SETS", "SQUASH_GEN2_TERMINAL_DIGEST_REUSE",
         "SQUASH_GEN2_WEEK_TEXT_REUSE", "SQUASH_GEN2_ARCHIVE_READERS")
MEMORY_LIMIT = 8192 * 1024
PLAYERS = 1040
SEED = 2030001


def write_json(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2), encoding="utf-8")


def child(output, db, target, rng, audited):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.domain.run_packages import canonical_hash
    from beta_engine.experiment_gen2 import native_creation

    original = bench._exec_and_save
    create = native_creation.create
    recover = bench._verify_saved_recovery
    commands = []
    phase = {}
    cpu_by_season = {}

    def pinned_create(*args, **kwargs):
        if rng == "v1":
            kwargs["weekly_rng"] = None
        return create(*args, **kwargs)

    def call(rt, action, command_id, **kwargs):
        ordinal = rt.cp.week.ordinal
        timers = kwargs["timers"]
        initial = dict(timers)
        wall, cpu = time.perf_counter(), time.process_time()
        result = original(rt, action, command_id, **kwargs)
        cpu_used = time.process_time() - cpu
        row = phase.setdefault(f"S{ordinal//61}/{action}", dict(n=0, wall_s=0.0, cpu_s=0.0,
                                                                preview_s=0.0, execute_s=0.0, save_s=0.0))
        row["n"] += 1
        row["wall_s"] += time.perf_counter() - wall
        row["cpu_s"] += cpu_used
        cpu_by_season[str(ordinal//61)] = cpu_by_season.get(str(ordinal//61), 0.0) + cpu_used
        for key in ("preview_s", "execute_s", "save_s"):
            row[key] += timers.get(key, 0.) - initial.get(key, 0.)
        commands.append((ordinal, action, command_id, rt.head_id, rt.head_root, canonical_hash(result)))
        if len(commands) % 25 == 0:
            print("FAX_PROGRESS", rng, target, "ordinal", ordinal, "commands", len(commands), flush=True)
        return result

    # The upstream multi-season reporter attaches a Finals edition ID to its
    # own Restore result, so do not feed a pre-Finals Restore into that code.
    # Preserve the measured independent earlier-week Restore outside the reporter.
    independent_restore = []
    def recover_early(db, run, branch, head, root, restore_target, restore_revision):
        if restore_target is None and target == 75:
            restore_target = next(c[3] for c in commands if c[0] == 67 and c[1] == "transition")
            cold, audit, restored = recover(db, run, branch, head, root, restore_target, restore_revision)
            assert restored is not None
            independent_restore.append(restored)
            return cold, audit, None
        return recover(db, run, branch, head, root, restore_target, restore_revision)

    with patch.object(native_creation, "create", pinned_create), patch.object(bench, "_exec_and_save", call), \
         patch.object(bench, "_verify_saved_recovery", recover_early):
        report = bench.run_benchmark(players=PLAYERS, seed=SEED, planned_seasons=3 if target == 183 else 2,
                      target_ordinal=target, db_path=db, verbose=False, verify_reopen_restore=True)
    if independent_restore:
        assert len(independent_restore)==1 and report["integrity"]["restore_check"] is None
        report["integrity"]["restore_check"]=independent_restore[0]
    assert [r[0] for r in commands if r[1] in {"transition","season-transition"}] == list(range(target))
    assert len({r[3] for r in commands}) == len(commands)
    assert report["serialization"].get("calls") and not report["serialization"].get("fallback", 0)
    assert report["integrity"]["restore_check"] is not None
    if target == 122 and rng == "v1":
        counts = report["sporting_counts"]
        assert len(commands) == 634 and counts["total_matches_played"] == 5258
        assert counts["ordinary_editions_confirmed"] == 75 and counts["finals_editions_confirmed"] == 1
    # Compare complete authenticated command traces while exposing only their aggregate digest.
    identity = canonical_hash({"commands": commands,
        "head": report["integrity"]["final_head_root"], "counts":report["sporting_counts"],
        "state": report["saved_state_digest"]})
    data = {"identity":identity, "target":target, "rng":rng, "commands":len(commands),
            "sporting_counts":report["sporting_counts"], "totals":report["totals"],
            "phase_timers":report["phase_timers"], "action_breakdown":phase,
            "command_cpu_by_season":cpu_by_season,"sqlite":report["sqlite"],
            "restore_s":report["integrity"]["restore_check"]["restore_s"],
            "weeks": report["weeks"], "season_sessions":report.get("session_by_season", [])}
    write_json(output, data)
    if audited:
        saved = bench._resume_metadata(db)
        cmd = [sys.executable, "-m", "beta_engine.experiment_gen2.internal", "audit", str(db),
               "--run",saved["run_id"],"--branch",saved["branch_id"]]
        start = time.perf_counter()
        result = json.loads(subprocess.check_output(cmd, text=True, timeout=100*60))
        assert result["steps"] == len(commands) and result["anchor"] == "not-used"
        data["full_replay"] = {"steps":result["steps"],"revisions":result["revisions"],
                               "wall_s":time.perf_counter()-start}
        write_json(output,data)


def tree_rss_kib(root):
    # Linux process group and PPID closure, sampled values include descendants.
    rows = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            fields = (entry/"stat").read_text().rsplit(")",1)[1].split()
            rows[int(entry.name)] = (int(fields[1]), int(fields[2]), int(fields[21]) * os.sysconf("SC_PAGE_SIZE") // 1024)
        except (OSError,ValueError,IndexError):
            continue
    members = {root} | {pid for pid, row in rows.items() if row[1] == root}
    while True:
        expanded = members | {pid for pid,row in rows.items() if row[0] in members}
        if expanded == members:
            break
        members = expanded
    return sum(rows[pid][2] for pid in members if pid in rows)


def leg(root, label, sha, target, rng, enabled, audited, out):
    from tools.gen2_benchmark_runner import safe_probe
    actual = subprocess.check_output(["git","rev-parse","HEAD"], cwd=root,text=True).strip()
    assert actual == sha
    before = safe_probe()
    env = dict(os.environ, PYTHONPATH=str(root/"src")+os.pathsep+str(root), PYTHONUNBUFFERED="1")
    for flag in FLAGS:
        env[flag] = "1" if enabled else "0"
    env.update(SQUASH_GEN2_CPP_CANONICAL="on", BETA_ENGINE_MATCH_WORKERS="0",
               SQUASH_GEN2_MAX_READERS="1", SQUASH_GEN2_SLOT_WORKERS="1",
               SQUASH_GEN2_SERIAL_RESULT_BYTES="1", PYTHONHASHSEED="0", PYTHONUTF8="1")
    with tempfile.TemporaryDirectory(prefix="night-fax-", dir=os.environ.get("RUNNER_TEMP")) as tmp:
        tmp = Path(tmp)
        result = tmp/"aggregate.json"
        peak = 0
        start = time.monotonic()
        print("START", label, sha[:12], rng, target, flush=True)
        command = [sys.executable,str(Path(__file__).resolve()),"child", str(result), str(tmp/"career.sqlite"),
                   str(target),rng,"1" if audited else "0"]
        with subprocess.Popen(command,cwd=root,env=env,start_new_session=True) as proc:
            try:
                while proc.poll() is None:
                    peak = max(peak, tree_rss_kib(proc.pid))
                    if peak >= MEMORY_LIMIT or time.monotonic()-start > (220 if audited else 105)*60:
                        raise RuntimeError(f"{label} hit sampled tree memory or leg time bound: {peak//1024} MiB")
                    time.sleep(.5)
                if proc.returncode:
                    raise RuntimeError(f"{label} failed, exit {proc.returncode}")
            finally:
                if proc.poll() is None:
                    os.killpg(proc.pid, signal.SIGTERM)
                    try:
                        proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(proc.pid, signal.SIGKILL)
                if result.exists():
                    row = json.loads(result.read_text())
                    row.update(label=label, sha=sha, process_tree_peak_sampled_mib=round(peak/1024,2),
                               runner_before=before, runner_after=safe_probe(), flags_enabled=enabled)
                    write_json(out/f"{label}.json",row)
        print("COMPLETE", label, peak//1024, "MiB sampled process tree", flush=True)
        return row


def main():
    if len(sys.argv)>1 and sys.argv[1]=="child":
        _,_,out,db,target,rng,audit=sys.argv
        child(Path(out),Path(db),int(target),rng,audit=="1")
        return
    from tools.gen2_benchmark_runner import assess_runner
    p=argparse.ArgumentParser()
    p.add_argument("--base",type=Path)
    p.add_argument("--base-sha")
    p.add_argument("--candidate",type=Path,required=True)
    p.add_argument("--candidate-sha",required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--mode",choices=("paired","endurance","flags"),required=True)
    args=p.parse_args()
    args.output.mkdir()
    def compare(a,b,label):
        same = a["identity"]==b["identity"]
        keys = ("season0_preseason_wall_s","season1_wall_s","total_wall_s","total_cpu_s","cold_reopen_s","audit_checkpoint_s","peak_rss_mb")
        result = {"exact_saved_result_parity":same,"runner_assessment":assess_runner([a,b]),
                  "deltas_pct":{k:100*(b["totals"][k]/a["totals"][k]-1) for k in keys
                                if same and a["totals"][k]>0},
                  "restore_change_pct":100*(b["restore_s"]/a["restore_s"]-1) if same and a["restore_s"]>0 else None}
        write_json(args.output/f"{label}.json",result)
        if not same:
            raise RuntimeError("Exact Saved/receipt/state identity differs")
    if args.mode=="paired":
        early_b = leg(args.candidate,"B-W14",args.candidate_sha,75,"v1",False,False,args.output)
        early_a = leg(args.base,"A-W14",args.base_sha,75,"v1",False,False,args.output)
        compare(early_a,early_b,"w14-pair")
        assert max(early_a["process_tree_peak_sampled_mib"],early_b["process_tree_peak_sampled_mib"])<7800
        a=leg(args.base,"A-S1",args.base_sha,122,"v1",False,False,args.output)
        b=leg(args.candidate,"B-S1",args.candidate_sha,122,"v1",False,False,args.output)
        compare(a,b,"full-pair")
    elif args.mode=="flags":
        a=leg(args.candidate,"off-W14",args.candidate_sha,75,"v1",False,False,args.output)
        b=leg(args.candidate,"on-W14",args.candidate_sha,75,"v1",True,False,args.output)
        compare(a,b,"flag-pair")
    else:
        a=leg(args.candidate,"v2-W14",args.candidate_sha,75,"v2",False,False,args.output)
        assert a["process_tree_peak_sampled_mib"]<7800
        leg(args.candidate,"v2-S2",args.candidate_sha,183,"v2",False,True,args.output)


if __name__=="__main__":
    main()
