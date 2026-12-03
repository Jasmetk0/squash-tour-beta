"""04C: bounded whole Save A/B on identical prepared dirty DB backups."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from statistics import median

import pytest

pytestmark = [pytest.mark.pr_critical, pytest.mark.skipif(sys.platform != "linux", reason="Linux RSS")]


def test_full_save_ab_experiment04c(tmp_path, prepared_slots, capsys):
    from tests.api.test_calendar_global_slots import copy_database
    from tests.api.test_calendar_tour_flow import command, execute, inspect
    from tests.api.test_saved_revision_history_api import ApiServer

    setup = tmp_path / "setup.db"
    copy_database(prepared_slots, setup)
    with ApiServer(database_url=f"sqlite:///{setup}") as server:
        execute(server, command(inspect(server), "next-match", name="experiment04c-full-save"))
        assert not inspect(server)["saved"]
    fixture = tmp_path / "dirty-fixture.db"
    copy_database(setup, fixture)
    with fixture.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    root = Path(__file__).resolve().parents[2]
    results = []
    # Two independent processes per variant; exploratory, not statistical proof.
    for i, mode in enumerate(("a", "b", "b", "a")):
        out = subprocess.check_output(
            [sys.executable, str(root / "scripts/benchmark_full_save_experiment04c.py"),
             "--input", str(fixture), "--input-sha256", sha,
             "--db", str(tmp_path / f"case-{i}.db"), "--variant", mode],
            cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
            text=True, timeout=100,
        )
        results.append(json.loads(out.strip().splitlines()[-1]))
    for key in ("input_sha256", "request_sha256", "pending_sha256", "payload_sha256",
                "receipt_sha256", "inspection_sha256", "content_hash"):
        assert len({r[key] for r in results}) == 1, (key, results)
    assert all(r["reopen_equal"] for r in results)
    summary = {}
    for mode in ("a", "b"):
        group = [r for r in results if r["variant"] == mode]
        summary[mode] = {key: median(r[key] for r in group)
                         for key in ("wall_s", "cpu_s", "peak_before_save_kib", "peak_after_save_kib")}
    with capsys.disabled():
        print("EXPERIMENT04C_FULL_SAVE_AB " + json.dumps(
            {"summary": summary, "runs": results, "fixture_bytes": fixture.stat().st_size},
            sort_keys=True), flush=True)
