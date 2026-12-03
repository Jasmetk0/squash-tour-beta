"""One short isolated production-kernel experiment, no Saved claims."""
import json
import os
from pathlib import Path
import sys
import pytest
from tests.api.test_experiment_03_health_stream_native_ab import BASE, git, run

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]


def test_experiment03_sporting_age_hoist(tmp_path, capsys):
    assert git(ROOT, "cat-file", "-t", BASE) == "commit"
    checkout = tmp_path / "baseline"
    git(ROOT, "worktree", "add", "--detach", str(checkout), BASE)
    try:
        env = {**os.environ,
               "PYTHONPATH": f"{checkout / 'src'}{os.pathsep}{checkout}",
               "PYTHONHASHSEED": "0"}
        output = run(checkout, [sys.executable, "-B",
                     str(ROOT / "scripts/experiment_03_sporting_age.py")], env=env)
        rows = [line for line in output.splitlines() if line.startswith("EXPERIMENT03_SPORTING_AGE ")]
        assert len(rows) == 1, output[-8000:]
        records = json.loads(rows[0].split(" ", 1)[1])
        assert len(records) == 3
        assert git(checkout, "rev-parse", "HEAD") == BASE
        assert not git(checkout, "status", "--porcelain", "--untracked-files=no")
        with capsys.disabled():
            print(rows[0], flush=True)
    finally:
        git(ROOT, "worktree", "remove", "--force", str(checkout))
