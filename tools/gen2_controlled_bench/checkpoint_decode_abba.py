"""One fixed synthetic W52 ABBA of identical startup observers; no HTTP GET."""

import argparse
import json
import os
import statistics
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from beta_engine.experiment_gen2.inspection_budget import _available

from .cold_saved_inspect import check_source, digest

EXPECTED = {
    "checked_sha256": "5a1fa952c587d4bd0c117ae39787945fbff53d0618f7f96fa39e3cdcb99b010f",
    "saved_head": "gen2-saved-4211dd4cd098499586df0da11daa22c9",
    "saved_root": "f9b2345eec95619946440bf1650428f0cf690c2d2959b7da0e1c4bb20ff8b061",
    "checkpoint_fingerprint": "5aaaaf545da40899918192a6b80c847144a334150411358dac5280fa478ee695",
    "tour_fingerprint": "d04509421d4ed9b7a21688fac8972278fd3036542a9022142f6ab141c2a37c71",
    "database_bytes": 108695552,
    "full_get_executed": False,
    "revisions": 163,
}
MIB = 1024 * 1024
RUN = "run-dd18cf34e1e004c245c66d8974c5223f"
BRANCH = "branch-dd18cf34e1e004c245c66d8974c5223f"
OBSERVER = Path("tools/gen2_controlled_bench/cold_saved_inspect.py")
RUNTIME = "src/beta_engine/experiment_gen2/runtime_l5.py"
SEMANTIC_CALLS = ("_decode_cp", "decode_checkpoint_event", "canonical_evidence", "cp_fingerprint",
                  "_validate_tour", "check_head", "validate_origin", "authenticated_lineage", "verify_live_sources")


def git(path, *args):
    return subprocess.check_output(["git", "-C", path, *args], text=True).strip()


def attest(payload):
    if any(payload.get(key) != value for key, value in EXPECTED.items()):
        raise ValueError("The exact generated startup output or Saved identity differs")
    phases = {row["function"]: row["calls"] for row in
              payload["startup"]["largest_project_cumulative"] + payload["startup"]["startup_phases_nested"]}
    counts = {name: phases.get(name) for name in SEMANTIC_CALLS}
    if not all(type(count) is int and count > 0 for count in counts.values()):
        raise ValueError("The selected mandatory proof phases were not observed")
    if counts["decode_checkpoint_event"] != 84 or counts["canonical_evidence"] != 40:
        raise ValueError("Unexpected checkpoint event or canonical slot validator counts")
    return {"selected_validation_calls": counts, "ledger": payload["startup_ledger_counters"]}


class AdmissionStopped(RuntimeError):
    """No new arm on insufficient resources."""


def deadline_arg(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError("Supply an aware ISO 8601 cutoff")
    return parsed.astimezone(UTC)


def require_capacity(temp, minimum_memory, minimum_disk):
    stat = os.statvfs(temp)
    free = stat.f_bavail * stat.f_frsize
    memory = _available()
    if sys.platform != "linux" or memory is None or memory < minimum_memory or free < minimum_disk:
        raise AdmissionStopped(f"Insufficient observed capacity: memory={memory}; disk={free}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "candidate", "checkpoint", "tmp-dir", "progress"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--deadline", type=deadline_arg, required=True)
    parser.add_argument("--timeout-s", type=int, default=150)
    parser.add_argument("--min-memory-mib", type=int, default=4608)
    parser.add_argument("--min-free-mib", type=int, default=512)
    args = parser.parse_args()
    if not (60 <= args.timeout_s <= 240 and min(args.min_memory_mib, args.min_free_mib) > 0):
        parser.error("Use positive capacity floors and observer timeout 60–240 seconds")
    paths = {"A": args.baseline.resolve(), "B": args.candidate.resolve()}
    heads = {key: git(path, "rev-parse", "HEAD") for key, path in paths.items()}
    for path in paths.values():
        if git(path, "status", "--porcelain", "--untracked-files=no"):
            parser.error("Use clean committed observer checkouts")
    if (paths["A"] == paths["B"] or digest(paths["A"] / OBSERVER) != digest(paths["B"] / OBSERVER)
            or git(paths["B"], "diff", "--name-only", heads["A"], heads["B"], "--", "src") != RUNTIME):
        parser.error("The observer must match and only the candidate runtime_l5 source may differ")
    source = args.checkpoint.absolute()
    check_source(source, EXPECTED["checked_sha256"])
    if source.stat().st_size != EXPECTED["database_bytes"]:
        parser.error("Expected exact generated W52 source length")
    temp = args.tmp_dir.resolve()
    with args.progress.open("x", encoding="utf-8") as output:
        def emit(stage, **fields):
            print(json.dumps({"stage": stage, **fields}, sort_keys=True), file=output, flush=True)

        memory, disk = args.min_memory_mib * MIB, args.min_free_mib * MIB
        metric = {"A": [], "B": []}
        previous = None
        try:
            for leg, label in enumerate("ABBA", 1):
                seconds_left = (args.deadline - datetime.now(UTC)).total_seconds()
                if seconds_left <= args.timeout_s + 20:  # no new arm crossing cutoff
                    raise AdmissionStopped("Not enough time for another profiling arm and cleanup")
                require_capacity(temp, memory, disk + EXPECTED["database_bytes"])
                base = paths[label]
                env = {**os.environ, "PYTHONPATH": f"{base / 'src'}:{base}", "PYTHONDONTWRITEBYTECODE": "1"}
                command = [
                    sys.executable, "-m", "tools.gen2_controlled_bench.cold_saved_inspect",
                    "--synthetic", str(source), "--tmp-dir", str(temp), "--run-id", RUN, "--branch-id", BRANCH,
                    "--saved-head", EXPECTED["saved_head"], "--saved-root", EXPECTED["saved_root"],
                    "--sha256", EXPECTED["checked_sha256"], "--startup-only", "--profile", "--startup-rss",
                ]
                process = subprocess.run(command, cwd=base, env=env, capture_output=True, text=True,
                                         timeout=args.timeout_s, check=True)
                payload = json.loads(process.stdout)
                proof = attest(payload)
                if previous is None:
                    previous = proof
                if proof != previous:
                    raise ValueError("The two observers did not verify identical semantic/read counters")
                metric[label].append((payload["startup"]["wall_s"], payload["startup"]["cpu_s"],
                                      payload["peak_parent_rss_linux_kib"]))
                emit("exact_arm", leg=leg, label=label, source=heads[label], proof=proof, observer=payload)
        except (AdmissionStopped, ValueError, OSError, subprocess.SubprocessError) as exc:
            emit("blocked_or_failed", error_type=type(exc).__name__, detail=str(exc)[:2048])
            return 75
        finally:
            check_source(source, EXPECTED["checked_sha256"])
        emit("exact_abba", source_unchanged=True, observer_sha256=digest(paths["A"] / OBSERVER),
             medians={arm: dict(zip(("lifespan_wall_s", "lifespan_cpu_s", "peak_parent_rss_linux_kib"),
                                   map(statistics.median, zip(*rows, strict=True)), strict=True))
                      for arm, rows in metric.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
