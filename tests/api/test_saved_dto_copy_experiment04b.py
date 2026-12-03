"""04B: A/B on one genuine Saved checkpoint/tour/evidence DTO; not a season benchmark."""
import json
import os
from pathlib import Path
import subprocess
import sys
from statistics import median

import pytest

pytestmark = [pytest.mark.pr_critical, pytest.mark.skipif(sys.platform != "linux", reason="Linux RSS")]


def test_experiment04b_saved_dto_copy_ab(tmp_path, prepared_slots, capsys):
    from beta_engine.domain.run_revisions import canonical_json
    from tests.api.test_calendar_global_slots import copy_database
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    from tests.api.test_saved_revision_history_api import ApiServer

    db = tmp_path / "source.db"
    copy_database(prepared_slots, db)
    with ApiServer(database_url=f"sqlite:///{db}") as server:
        execute(server, command(inspect(server), "next-match", name="experiment04b-copy"))
        receipt = save_tour(server)
        repo = server.app.state.runtime.repository
        record = repo.get_branch_saved_revision(revision_id=receipt["revision_id"])
        assert record.payload["content"]["calendar_player_sporting_checkpoint"]["state"]["schema_version"] == "calendar_sporting_checkpoint.v13"
        fixture = tmp_path / "actual-saved-payload.json"
        fixture.write_bytes(canonical_json(record.payload).encode())
    root = Path(__file__).resolve().parents[2]
    results = []
    for mode in ("a", "b", "b", "a", "a", "b"):
        out = subprocess.check_output(
            [sys.executable, str(root / "scripts/benchmark_saved_dto_copy_experiment04b.py"),
             "--input", str(fixture), "--variant", mode],
            cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
            text=True, timeout=60,
        )
        results.append(json.loads(out.strip().splitlines()[-1]))
    assert len({r["input_sha256"] for r in results}) == 1
    assert len({r["result_sha256"] for r in results}) == 1
    summary = {}
    for mode in ("a", "b"):
        group = [r for r in results if r["variant"] == mode]
        summary[mode] = {
            "wall_s": median(median(t[0] for t in r["times_wall_cpu_s"]) for r in group),
            "cpu_s": median(median(t[1] for t in r["times_wall_cpu_s"]) for r in group),
            "peak_rss_kib": median(r["peak_rss_kib"] for r in group),
        }
    with capsys.disabled():
        print("EXPERIMENT04B_COPY_AB " + json.dumps({"summary": summary, "runs": results},
                                                 sort_keys=True), flush=True)
