"""Compare exact reviewed Entry cutoff hash reuse on real generated early FAX."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch


def child(path):
    from tools import bench_fax_v03_full_season as bench
    bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio

    original = bench._exec_and_save
    get_fingerprint = EntryPortfolio.fingerprint.fget
    active = False
    hashes = 0
    decisions = 0
    decision_s = 0.0
    heads = []

    def fingerprint(pilot):
        nonlocal hashes
        if active:
            hashes += 1
        return get_fingerprint(pilot)

    def measured(rt, action, command_id, **kwargs):
        nonlocal active, decisions, decision_s
        if action == "resolve-live-entry" and (kwargs.get("data") or {}).get("stage") == "decide":
            if active:
                raise RuntimeError("Nested Entry decision")
            start = time.perf_counter()
            active = True
            try:
                result = original(rt, action, command_id, **kwargs)
            finally:
                active = False
            decisions += 1
            decision_s += time.perf_counter() - start
            return result
        if action in ("transition", "season-transition"):
            ordinal = rt.cp.week.ordinal
            result = original(rt, action, command_id, **kwargs)
            heads.append((ordinal, rt.head_id, rt.head_root))
            return result
        return original(rt, action, command_id, **kwargs)

    with patch.object(bench, "_exec_and_save", measured), patch.object(
            EntryPortfolio, "fingerprint", property(fingerprint)):
        report = bench.run_benchmark(
            players=1040, seed=2030001, planned_seasons=2,
            target_ordinal=70, verify_reopen_restore=True, verbose=False)
    if [row[0] for row in heads] != list(range(70)) or not decisions or not hashes:
        raise RuntimeError("Incomplete Entry or weekly Saved coverage")
    if len({row[1] for row in heads}) != len(heads):
        raise RuntimeError("Missing new Saved revision for a transition")
    if report["serialization"].get("fallback", 0) or not report["serialization"].get("calls"):
        raise RuntimeError("Missing native canonical encoding evidence")
    if report["totals"]["cold_reopen_s"] <= 0 or report["totals"]["audit_checkpoint_s"] <= 0:
        raise RuntimeError("Cold Reopen/audit was not exercised")
    c = report["config"]
    if (c["players"], c["seed"], c["planned_seasons"], c["target_ordinal"], c["cpp_canonical"]) != (1040, 2030001, 2, 70, "on"):
        raise RuntimeError("Unexpected benchmark inputs")
    with path.open("x", encoding="utf-8") as out:
        json.dump({"identity": {"config": c, "counts": report["sporting_counts"],
            "head": report["integrity"], "digest": report["saved_state_digest"],
            "finals": report["finals_reservations"], "weekly": heads},
            "metrics": {"decision_commands": decisions, "portfolio_hash_calls": hashes,
                        "decision_s": decision_s,
                        "s1_entry_s": sum(r["entry_s"] for r in report["weeks"] if r["season"] == 1),
                        "s1_week_wall_s": sum(r["wall_s"] for r in report["weeks"] if r["season"] == 1),
                        "total_wall_s": report["totals"]["total_wall_s"],
                        "peak_rss_mib": report["totals"]["peak_rss_mb"]}}, out)


def leg(root, ref, variant):
    actual = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if actual != ref:
        raise RuntimeError("Unexpected measured revision")
    print(f"Starting {variant} on generated 1040-player FAX, ordinal 70", flush=True)
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root / "src") + os.pathsep + str(root)
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as folder:
        result, log = Path(folder) / "result.json", Path(folder) / "private.log"
        with log.open("x", encoding="utf-8") as out:
            proc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "child", str(result)],
                                  cwd=root, env=env, stdout=out, stderr=subprocess.STDOUT,
                                  timeout=80*60, check=False)
        if proc.returncode:
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            raise RuntimeError(f"Actual {variant} failed: {proc.returncode}; "
                               + (lines[-1][:350] if lines else "no diagnostic"))
        data = json.loads(result.read_text(encoding="utf-8"))
    metrics = {**data["metrics"], "variant": variant, "tested_sha": ref}
    print(json.dumps(metrics, sort_keys=True), flush=True)
    return data["identity"], metrics


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "child":
        child(Path(sys.argv[2]))
        return
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True)
    p.add_argument("--candidate", type=Path, required=True)
    p.add_argument("--base-sha", required=True)
    p.add_argument("--candidate-sha", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    legs = []
    try:
        a, ma = leg(args.base.resolve(), args.base_sha, "A")
        legs.append(ma)
        b, mb = leg(args.candidate.resolve(), args.candidate_sha, "B")
        legs.append(mb)
        if a != b:
            raise RuntimeError("Saved parity failed: " + ", ".join(k for k in a if a[k] != b[k]))
        if ma["decision_commands"] != mb["decision_commands"]:
            raise RuntimeError("Different Entry decision counts")
        if mb["portfolio_hash_calls"] >= ma["portfolio_hash_calls"]:
            raise RuntimeError("No verified reduction of package hash calls")
        comparison = {}
        for k in ("portfolio_hash_calls", "decision_s", "s1_entry_s",
                  "s1_week_wall_s", "total_wall_s", "peak_rss_mib"):
            comparison[k] = {"baseline": ma[k], "candidate": mb[k],
                             "change_pct": (mb[k] / ma[k] - 1) * 100}
        report = {"status": "completed", "exact_weekly_saved_parity": True,
                  "legs": legs, "comparison": comparison,
                  "timing_scope": "single same-runner A/B; package hash count instrumentation"}
        args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print("ENTRY_CUTOFF_AB_RESULT " + json.dumps(report, sort_keys=True), flush=True)
    except Exception as exc:
        args.output.write_text(json.dumps({"status": "failed", "error_type": type(exc).__name__,
                                           "legs": legs}, indent=2), encoding="utf-8")
        raise


if __name__ == "__main__":
    main()
