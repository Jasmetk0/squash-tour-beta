"""Run the actual MatchEngine differential in an isolated baseline checkout."""
import ast
import os
from pathlib import Path
import sys
import pytest
from tests.api.test_experiment_03_health_stream_native_ab import BASE, git, run

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]


def test_experiment03_edition_real_gate(tmp_path, capsys):
    checkout = tmp_path / "baseline"
    git(ROOT, "worktree", "add", "--detach", str(checkout), BASE)
    try:
        # The current experimental calendar_tour.py has precisely the
        # Round 6 runtime edit. Extract only that function, no other code.
        source = (ROOT / "src/beta_engine/domain/tournaments/calendar_tour.py").read_text()
        nodes = [n for n in ast.parse(source).body
                 if isinstance(n, ast.FunctionDef) and n.name == "edition_results"]
        assert len(nodes) == 1
        candidate = ast.get_source_segment(source, nodes[0])
        assert "edition_fingerprint = authority.edition.fingerprint" in candidate
        (checkout / "experiment03_candidate_function.txt").write_text(candidate)
        target = checkout / "tests/domain/test_experiment03_edition_real_inner.py"
        target.write_text((ROOT / "scripts/experiment_03_edition_real_test.py").read_text())
        env = {**os.environ,
               "PYTHONPATH": f"{checkout / 'src'}{os.pathsep}{checkout}",
               "PYTHONHASHSEED": "0"}
        try:
            output = run(checkout, [sys.executable, "-B", "-m", "pytest", "-q",
                         "-s", str(target), "--maxfail=1"], env=env, timeout=180)
        except AssertionError as exc:
            pytest.fail(str(exc.args[0][-1]), pytrace=False)
        lines = [line for line in output.splitlines() if line.startswith("EXPERIMENT03_EDITION_REAL ")]
        assert len(lines) == 1, output[-8000:]
        assert git(checkout, "rev-parse", "HEAD") == BASE
        assert not git(checkout, "status", "--porcelain", "--untracked-files=no")
        with capsys.disabled():
            print(lines[0], flush=True)
    finally:
        git(ROOT, "worktree", "remove", "--force", str(checkout))
