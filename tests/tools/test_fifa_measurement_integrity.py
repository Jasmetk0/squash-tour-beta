"""Run the offline proof on recorded FIFA measurements in a private process."""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

pytestmark = pytest.mark.pr_critical


def test_fifa_measurement_comparison_rejects_altered_evidence():
    root = Path(__file__).resolve().parents[2]
    script = root / "docs/diagnostics/test_suite22_overnight/fifa_fixtures/checks.py"
    with TemporaryDirectory() as work:
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join((str(root / "src"), str(root)))
        env["FIFA_MEASUREMENT_ROOT"] = str(Path(work).resolve())
        child = subprocess.run(
            [sys.executable, str(script)],
            check=True,
            text=True,
            capture_output=True,
            cwd=root,
            env=env,
        )
        assert "rejected 48 changes" in child.stdout
