"""Short, isolated Saved v2 A/B of ONLY the streaming Health history hash.

Runs the repository's existing real HTTP/SQLite diagnostic in two disposable
local worktrees. Never changes the experiment checkout, remote refs, CI policy
or baseline. One pair is correctness evidence and descriptive timing only.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

pytestmark = pytest.mark.smoke  # Completed experiment; explicit reproduction only.
ROOT = Path(__file__).resolve().parents[2]
BASE = "be945627247998984b065050d9f473dd9bd172cd"
TARGET = "src/beta_engine/domain/tournaments/calendar_native_tour_week.py"
HELPER = ROOT / "scripts/experiment_03_health_history_hash.py"
DRIVER = "scripts/profile_native_week_transition.py"


def run(cwd, args, *, timeout=180, env=None):
    p = subprocess.run(args, cwd=cwd, env=env, text=True,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       timeout=timeout)
    assert p.returncode == 0, (args, p.returncode, p.stdout[-18000:])
    return p.stdout


def git(cwd, *args):
    return run(cwd, ["git", *args], timeout=60).strip()


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def candidate(worktree):
    source = (worktree / TARGET).read_text()
    original = 'health_history_fingerprint=canonical_hash(\n            [h.model_dump(mode="json") for h in prepared_health]\n        ),'
    assert source.count(original) == 1
    helper_text = HELPER.read_text()
    functions = {n.name: ast.get_source_segment(helper_text, n)
                 for n in ast.parse(helper_text).body if isinstance(n, ast.FunctionDef)}
    # Exactly the previously tested streaming variant, no prefix/weakref cache.
    block = "\n\n".join(functions[name] for name in ("_append", "_finish", "streaming"))
    anchor = "\ndef prepare_native_tour_week("
    assert source.count(anchor) == 1
    new = source.replace(original, "health_history_fingerprint=streaming(prepared_health),")
    new = new.replace("from collections import OrderedDict\n", "import hashlib\nimport json\nfrom collections import OrderedDict\n", 1)
    new = new.replace(anchor, "\n" + block + "\n\n" + anchor, 1)
    (worktree / TARGET).write_text(new)
    git(worktree, "add", "--", TARGET)
    git(worktree, "-c", "user.name=Local Experiment", "-c",
        "user.email=experiment@example.invalid", "commit", "-m", "Local isolated streaming hash B")
    assert git(worktree, "diff", "--name-only", BASE, "HEAD") == TARGET
    return git(worktree, "rev-parse", "HEAD")


def history(worktree, database, env):
    # Independent fresh process, production history API checks the entire
    # reachable lineage, v2 materialization, exact logical payload and summary.
    code = """
import json,sys
from beta_engine.api.deps import build_runtime
from scripts.profile_native_week_ab import history
repo=build_runtime(database_url='sqlite:///'+sys.argv[1]).repository
print('EXPERIMENT03_HISTORY '+json.dumps(history(repo),sort_keys=True))
"""
    output = run(worktree, [sys.executable, "-B", "-c", code, str(database)], env=env)
    lines = [line for line in output.splitlines() if line.startswith("EXPERIMENT03_HISTORY ")]
    assert len(lines) == 1
    return json.loads(lines[0].split(" ", 1)[1])


def test_experiment03_streaming_native_saved_v2_ab(tmp_path, capsys):
    # pytest's existing changed-test selector already ensures the PR base
    # exists locally. No new network checkout is required or attempted here.
    assert git(ROOT, "cat-file", "-t", BASE) == "commit"
    a, b = tmp_path / "baseline", tmp_path / "candidate"
    created = []
    try:
        for directory in (a, b):
            git(ROOT, "worktree", "add", "--detach", str(directory), BASE)
            created.append(directory)
        b_sha = candidate(b)
        assert git(a, "rev-parse", "HEAD") == BASE
        envs = {v: {**os.environ, "PYTHONPATH": f"{v / 'src'}{os.pathsep}{v}",
                    "PYTHONHASHSEED": "0", "BETA_ENGINE_NEW_RUN_SAVED_STORAGE": "saved_v2"}
                for v in (a, b)}
        # Same real 8-player fixture with signed prospect arrivals and a
        # ranked 4-player Edition; generated once using unmodified baseline.
        fixture_dir = tmp_path / "fixture"
        run(a, [sys.executable, "-B", DRIVER, "prepare",
                "--out", str(fixture_dir), "--players", "8", "--width", "8",
                "--seasons", "2", "--born-per-week", "1",
                "--edition-size", "4", "--editions", "1",
                "--stop-season", "0", "--stop-week", "6"], env=envs[a])
        fixture = fixture_dir / "week-00-06.db"
        assert fixture.is_file()
        input_sha = sha(fixture)
        results = []
        for label, checkout in (("A", a), ("B", b)):
            out = tmp_path / ("result-" + label)
            run(checkout, [sys.executable, "-B", DRIVER, "measure",
                           "--input", str(fixture), "--sha256", input_sha,
                           "--root", str(out), "--action", "transition"],
                env=envs[checkout])
            timing = json.loads((out / "timings.json").read_text())
            restart = json.loads((out / "restart.json").read_text())
            full_history = history(checkout, out / "run.db", envs[checkout])
            assert timing["metadata"]["input_sha256"] == input_sha
            assert restart["metadata"]["input_sha256"] == input_sha
            assert timing["metadata"]["sqlite_quick_check"] == restart["metadata"]["sqlite_quick_check"] == "ok"
            assert len(full_history) == restart["metadata"]["saved_revisions"]
            assert full_history
            results.append((label, out, timing, restart, full_history))
        _, out_a, ta, ra, ha = results[0]
        _, out_b, tb, rb, hb = results[1]
        assert sha(fixture) == input_sha
        assert ta["metadata"]["git_sha"] == BASE
        assert tb["metadata"]["git_sha"] == b_sha
        assert (out_a / "expected.json").read_bytes() == (out_b / "expected.json").read_bytes()
        assert (out_a / "evidence.json").read_bytes() == (out_b / "evidence.json").read_bytes()
        assert ha == hb
        # The stock diagnostic also compares input, restart and exact evidence.
        report = json.loads(run(a, [sys.executable, "-B", DRIVER, "report",
                                   str(out_a), str(out_b)], env=envs[a]))
        assert report["identical"]
        # Emit exact evidence even on the stock pytest capture settings.
        with capsys.disabled():
            print("EXPERIMENT03_NATIVE_AB " + json.dumps({
                "baseline": BASE, "local_candidate": b_sha,
                "input_sha256": input_sha,
                "expected_sha256": sha(out_a / "expected.json"),
                "evidence_sha256": sha(out_a / "evidence.json"),
                "logical_history_sha256": hashlib.sha256(
                    json.dumps(ha, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                "revisions": len(ha), "history_equal": True,
                "timing": report, "A": ta, "B": tb,
                "restart_A": ra, "restart_B": rb,
            }, sort_keys=True), flush=True)
    finally:
        for directory in reversed(created):
            git(ROOT, "worktree", "remove", "--force", str(directory))
