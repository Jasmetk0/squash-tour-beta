"""One short, isolated correctness gate; never a performance benchmark or CI dispatcher."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

BASE = "be945627247998984b065050d9f473dd9bd172cd"
D = "tests/domain/"
ROUNDS = {
    1: ("affd82b1b4f0c715f4b00301688136211d68f058", ["calendar/test_run_calendar.py"]),
    2: ("8ba323e576b9fa03bbd1d1d3279f08c54a9a17a4", ["test_calendar_official_ranking.py"]),
    3: ("6e8f5b64d39b45fd491666756101866670dfc8e9", ["test_calendar_native_competition.py"]),
    5: ("7f4edb17d84695c0be2f8c37c428fbb7c5946c60", ["test_calendar_native_health_preparation.py"]),
    7: ("86a6fbcc24cd566fdf63952bee08b9bcd02f8b26", ["test_calendar_official_ranking.py"]),
    8: ("88bffab0067192b0d9dd83e386ae2db09896255f", ["test_calendar_sporting_week_kernel_equivalence.py", "test_calendar_native_sporting_intake.py"]),
    10: ("5d7786f957eb11ee569b2d94e8610f491fd77b1d", ["test_calendar_native_sporting_checkpoint.py"]),
    11: ("4589b3ee68ddc75f2e80ce24a13fe718112e7d0f", ["test_calendar_native_health_preparation.py"]),
    12: ("a24cd1ce72c1273d70d94939508b6d40fffeaff0", ["test_calendar_native_competition.py"]),
    14: ("bf46adf2047fe63f9bcc428f6859e7d7ec39fa36", ["test_calendar_global_slot_contracts.py"]),
    15: ("adc48671bde0e11f758d62c7863a7ad083193a73", ["test_calendar_global_slot_contracts.py"]),
    18: ("344c5e9504543cc0891e4656f477d6df97d6300a", ["test_calendar_native_groups_contract.py", "test_native_group_slot_dependencies.py"]),
    19: ("c9d64f9cbe8d60bff60f6b7859cc578e1a2d6292", ["test_calendar_official_ranking.py"]),
    20: ("35c5f51001f47c9248fb893239591d490e511a75", ["test_calendar_global_slot_contracts.py"]),
}


def git(repo, *args, data=None):
    return subprocess.run(["git", "-C", str(repo), *args], input=data,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True).stdout


def execute(repo, out, baseline, commit, tests, python, timeout, patch_only=False):
    out.mkdir(parents=True, exist_ok=False)
    results = {"baseline": baseline, "candidate_commit": commit, "variants": {}}
    try:
        parent = git(repo, "rev-parse", commit + "^").decode().strip()
        results["candidate_parent"] = parent
        git(repo, "merge-base", "--is-ancestor", baseline, commit)
        changed = git(repo, "diff", "--name-only", "--diff-filter=AM", parent, commit,
                      "--", "src/", "tests/").decode().splitlines()
        new_tests = [p for p in changed if p.startswith("tests/") and p.endswith(".py")]
        if not new_tests or not any(p.startswith("src/") for p in changed):
            raise ValueError("Missing runtime or test files in candidate commit")
        patch = git(repo, "diff", "--binary", parent, commit, "--", "src/", "tests/")
        (out / "candidate.patch").write_bytes(patch)
        results["changed_paths"] = changed
        with tempfile.TemporaryDirectory(prefix="engine-exp06-") as temp:
            for label in ("A", "B"):
                wt = Path(temp) / label
                git(repo, "worktree", "add", "--detach", str(wt), baseline)
                try:
                    if label == "B":
                        git(wt, "apply", "--check", "-", data=patch)
                        git(wt, "apply", "-", data=patch)
                    selected = tests + (new_tests if label == "B" else [])
                    for test in selected:
                        if not (wt / test).is_file():
                            raise FileNotFoundError(test)
                    info = results["variants"][label] = {"tests": selected, "status": "patch_ok"}
                    if patch_only:
                        continue
                    env = os.environ.copy()
                    env["PYTHONPATH"] = str(wt / "src")
                    cmd = [python, "-m", "pytest", "-q", "--maxfail=1", *selected]
                    info["command"] = cmd
                    st = time.monotonic()
                    with (out / f"{label}.log").open("wb") as log:
                        try:
                            proc = subprocess.run(cmd, cwd=wt, env=env, stdout=log,
                                                  stderr=subprocess.STDOUT, timeout=timeout)
                            info.update(returncode=proc.returncode,
                                        status="passed" if proc.returncode == 0 else "failed")
                        except subprocess.TimeoutExpired:
                            info.update(status="timeout")
                    info["elapsed_s"] = time.monotonic() - st
                finally:
                    git(repo, "worktree", "remove", "--force", str(wt))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        results["error"] = str(exc)
        if isinstance(exc, subprocess.CalledProcessError):
            results["stderr"] = exc.stderr.decode(errors="replace") if exc.stderr else ""
    finally:
        (out / "result.json").write_text(json.dumps(results, indent=2) + "\n")
    expected = "patch_ok" if patch_only else "passed"
    return 0 if "error" not in results and all(results["variants"].get(v, {}).get("status") == expected for v in ("A", "B")) else 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("round", type=int, choices=sorted(ROUNDS))
    p.add_argument("--repo", type=Path, default=Path.cwd())
    p.add_argument("--output", type=Path, required=True, help="New directory outside the tested worktrees")
    p.add_argument("--python", default=sys.executable)
    p.add_argument("--timeout", type=int, default=180)
    p.add_argument("--patch-only", action="store_true", help="Check isolated patch applicability without running pytest")
    a = p.parse_args()
    if a.timeout <= 0:
        p.error("timeout must be positive")
    sha, tests = ROUNDS[a.round]
    return execute(a.repo.resolve(), a.output.resolve(), BASE, sha,
                   [D + test for test in tests], a.python, a.timeout, a.patch_only)


if __name__ == "__main__":
    raise SystemExit(main())
