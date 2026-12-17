"""Run strict Fast CI audit/shards on two exact existing native test modules."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tarfile
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

SOURCE = "6d5872444fab1460154223bbe4ac7788a7176ae9"
TREE = "70498f3220ff14cb1c10de4c71c2039806c4490a"
CASE_BRANCH = "tests/api/test_gen2_branch_ownership.py"
CASE_PROOFS = "tests/infrastructure/test_calendar_native_component_proof_dependencies.py"
EXPECTED = (
    tuple(CASE_BRANCH + "::test_pointer_requires_its_own_saved_head[" + item + "]"
          for item in ("foreign-run", "missing", "foreign-branch", "wrong-root")),
    tuple(CASE_PROOFS + "::test_native_proof_does_not_cross_a_changed_dependency[" + item + "]"
          for item in ("calendar_tour_authority", "player_lifecycle", "player_health_state", "run_prospect_source")),
)
TRACKED = (
    ".github/requirements/fast-ci-linux.lock.txt", ".gitignore", "pyproject.toml", "src",
    "tests/__init__.py", "tests/conftest.py", "tests/api/conftest.py", "tests/support",
    CASE_BRANCH, CASE_PROOFS, "tools/run_pr_critical_shard.py", "tools/pytest_telemetry.py",
    "tools/verify_critical_matrix.py", "tools/fast_ci_critical_witness.json",
    "tools/fast_ci_observed_module_seconds.json", "tools/check_fast_ci_python_lock.py",
)
LOCAL_RUN = "1904257"


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def command(*args, cwd, env=None, timeout=30):
    proc = subprocess.run(args, cwd=cwd, env=env, timeout=timeout, text=True, capture_output=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"{args[0]} returned {proc.returncode}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def git(cwd, *args):
    return command("git", "--no-replace-objects", "-c", "user.name=CI Cohort", "-c",
                   "user.email=ci-cohort@example.invalid", *args, cwd=cwd).strip()


def snapshot(source, work):
    repo, archive = work / "repo", work / "source.tar"
    repo.mkdir()
    with archive.open("xb") as output:
        subprocess.run(["git", "--no-replace-objects", "archive", SOURCE, *TRACKED], cwd=source,
                       stdout=output, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, check=True, timeout=30)
    with tarfile.open(archive, "r:") as tracked:
        tracked.extractall(repo, filter="data")
    git(repo, "init", "-q")
    git(repo, "add", "--all")
    tree = git(repo, "write-tree")
    base = git(repo, "commit-tree", tree, "-m", "Local diagnostic base")
    head = git(repo, "commit-tree", tree, "-m", "Local diagnostic head")
    merge = git(repo, "commit-tree", tree, "-p", base, "-p", head, "-m", "Local diagnostic merge")
    git(repo, "update-ref", "HEAD", merge)
    need(not git(repo, "status", "--porcelain", "--untracked-files=all"), "Incomplete scratch checkout")
    return repo, base, head, merge


def load(path):
    summary = json.loads((path / "summary.json").read_bytes())
    raw = (path / "events.jsonl").read_bytes()
    return summary, [json.loads(row) for row in raw.splitlines()], raw


def check_trace(path, expected, fixture, verifier):
    summary, rows, _ = load(path)
    ids, phases = verifier.read_events(path / "events.jsonl", summary, strict=True)
    need(ids == list(expected), "Wrong real ordered cohort selection")
    need(list(phases) == list(expected), "Real phases changed order")
    for node in expected:
        need(phases[node] == [("setup", "passed"), ("call", "passed"), ("teardown", "passed")],
             "Missing successful real phase")
    setup = [row for row in rows if row["kind"] == "fixture_setup" and row["fixture"].endswith("::" + fixture)]
    need([row["owner_node_id"] for row in setup] == list(expected) and all(
        row["scope"] == "function" and row["seconds"] >= 0 for row in setup
    ), "Real fixture executions did not follow the exact cohort roster")
    return len(setup)


def expect_rejection(source, root, reason):
    try:
        source.verify(root, [0, 1])
    except ValueError as exc:
        need(reason in str(exc), f"Wrong rejection: {exc}")
        return str(exc)
    raise RuntimeError(f"Expected strict rejection: {reason}")


def prove(work, source):
    repo, base, head, merge = snapshot(source, work)
    evidence = work / "evidence"
    evidence.mkdir()
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("GITHUB_", "TEST_TELEMETRY_", "PYTEST_", "GLOBAL_SLOT_",
                                  "NATIVE_GROUP_", "SAVED_V2_", "G2_", "SQUASH_", "BETA_ENGINE_"))}
    env.update(PYTHONHASHSEED="0", PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(repo / "src"),
               PYTEST_ADDOPTS="-p no:cacheprovider", TEST_TELEMETRY_PR_HEAD=head, TEST_TELEMETRY_PR_BASE=base,
               GITHUB_SHA=merge, GITHUB_RUN_ID=LOCAL_RUN, GITHUB_RUN_ATTEMPT="1", GITHUB_EVENT_NAME="pull_request",
               GITHUB_WORKFLOW="Fast CI", ImageVersion="20261217.0.0")
    command(sys.executable, "tools/check_fast_ci_python_lock.py", cwd=repo, env=env)
    script = "tools/run_pr_critical_shard.py"
    labels = ("collection", "shard-0", "shard-1")
    wall = {}
    for index, label in enumerate(labels):
        args = ("--audit",) if index == 0 else ("--partition", str(index - 1))
        env["GITHUB_JOB"] = "backend-preflight" if index == 0 else "backend-critical-shards"
        tick = time.monotonic()
        command(sys.executable, script, "--partitions", "2", "--telemetry-dir",
                str(evidence / f"pytest-{label}-attempt-1"), *args, cwd=repo, env=env)
        wall[label] = round(time.monotonic() - tick, 3)

    # Read the unchanged verifier from the proven scratch checkout. Never give the
    # diagnostic restricted witness to the production command or publish a receipt.
    os.chdir(repo)
    sys.path[:0] = [str(repo)]
    from tools import verify_critical_matrix as verifier

    proof = verifier.checkout_proof(head, base, merge, 1)
    run = verifier.CriticalRun(LOCAL_RUN, head, proof)
    expect_rejection(run, evidence, "below reviewed minimum")
    audit = evidence / "pytest-collection-attempt-1"
    all_expected = list(EXPECTED[0] + EXPECTED[1])
    summary, rows, _ = load(audit)
    need(rows == [{"kind": "selection", "node_ids": all_expected}], "Unexpected audit nodes or execution")
    need(summary["partition_counts"] == [4, 4], "Expected two equally sized nonempty real shards")
    paths = [evidence / f"pytest-shard-{i}-attempt-1" for i in range(2)]
    actual = [load(path) for path in paths]
    audits = summary["partition_node_sha256"]
    need(audits == [verifier.ordered_node_digest(exact) for exact in EXPECTED], "Wrong partition digests")
    fixtures = [check_trace(path, exact, fixture, verifier) for path, exact, fixture in zip(
        paths, EXPECTED, ("tmp_path", "monkeypatch"), strict=True)]
    witness = set(all_expected)
    with (patch.object(verifier, "MIN_CRITICAL", len(witness)),
          patch.object(verifier, "REQUIRED_CRITICAL", witness),
          patch.object(verifier, "critical_witness", lambda: witness)):
        need(run.verify(evidence, [0, 1]) == dict.fromkeys(all_expected, "passed"),
             "Strict validation did not reproduce all genuinely run cases")
        # Swap the exact genuine event bodies, including fixture and phase
        # records. Each claim stays four passing, ordered, whole-module cases
        # with recomputed file checksum and genuine Actions-scoped metadata.
        for index, target in enumerate(paths):
            own_summary = actual[index][0]
            raw = actual[1 - index][2]
            own_summary["events_sha256"] = hashlib.sha256(raw).hexdigest()
            (target / "events.jsonl").write_bytes(raw)
            (target / "summary.json").write_text(json.dumps(own_summary))
        failure = expect_rejection(run, evidence, "ordered partition digest")

    return {"source_commit": SOURCE, "source_tree": TREE, "scratch_merge": merge,
            "audit_and_shards_wall_s": wall, "shard_sizes": [4, 4], "ordered_node_sha256": audits,
            "passed_test_phases": 24, "reviewed_fixture_setups": fixtures,
            "strict_full_witness_rejects_restricted_cohort": True, "same_size_swap_rejected": failure,
            "scratch_run_is_hosted": False, "production_receipt_emitted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-checkout", type=Path, required=True)
    source = parser.parse_args().source_checkout.resolve(strict=True)
    need(git(source, "rev-parse", "HEAD") == SOURCE and git(source, "rev-parse", "HEAD^{tree}") == TREE
         and not git(source, "status", "--porcelain", "--untracked-files=all"), "Use a clean exact source checkout")
    with TemporaryDirectory(prefix="fast-ci-local-real-cohort-") as work:
        verdict = prove(Path(work), source)
    print(json.dumps(verdict, sort_keys=True))


if __name__ == "__main__":
    main()
