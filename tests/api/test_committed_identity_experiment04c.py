"""04C: actual successful Save handoff and bounded A/B of its exact key calculation."""
import json
import os
from pathlib import Path
import subprocess
import sys
from statistics import median

import pytest

pytestmark = [pytest.mark.pr_critical, pytest.mark.skipif(sys.platform != "linux", reason="Linux RSS")]


def test_actual_committed_payload_identity_experiment04c(tmp_path, prepared_slots, monkeypatch, capsys):
    from beta_engine.domain.run_revisions import canonical_json
    from beta_engine.infrastructure.db import native_fork_source_projection as projection
    from beta_engine.infrastructure.db.calendar_standalone_match_state import decode_prevalidated_calendar_sources
    from scripts.benchmark_committed_identity_experiment04c import committed_text_identity
    from tests.api.test_calendar_global_slots import copy_database
    from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
    from tests.api.test_saved_revision_history_api import ApiServer

    db = tmp_path / "source.db"
    copy_database(prepared_slots, db)
    observed = []
    original_handoff = projection.remember_committed_global_sources
    original_identity = projection._value_identity

    def handoff(repository, source, captured, **kwargs):
        # This invocation is inside the existing coordinator's post-commit
        # handoff, not a generic cache lookup. Verify byte ownership before the
        # prototype is allowed to substitute a single full-payload key.
        text = kwargs.get("_payload_text")
        assert kwargs["_take_ownership"] is True
        assert type(text) is str and text.isascii()
        assert canonical_json(source.payload) == text
        expected = original_identity(source.run_id, source.branch_id, source.payload)
        assert expected[0] <= projection.MAX_GLOBAL_TOUR_BYTES
        actual = committed_text_identity(source.run_id, source.branch_id, text)
        assert actual == expected
        uses = []
        def identity(run_id, branch_id, payload):
            if payload is source.payload and (run_id, branch_id) == (source.run_id, source.branch_id):
                uses.append(1)
                return actual
            return original_identity(run_id, branch_id, payload)
        # In this disposable single-request test process only. All other
        # component/evidence keys and the original handoff remain unchanged.
        with monkeypatch.context() as local:
            local.setattr(projection, "_value_identity", identity)
            original_handoff(repository, source, captured, **kwargs)
        assert uses == [1]
        observed.append((text, actual, source.revision_id))

    with ApiServer(database_url=f"sqlite:///{db}") as server:
        execute(server, command(inspect(server), "next-match", name="experiment04c-key"))
        with monkeypatch.context() as local:
            local.setattr(projection, "remember_committed_global_sources", handoff)
            receipt = save_tour(server)
        assert len(observed) == 1
        text, identity, revision_id = observed[0]
        assert receipt["revision_id"] == revision_id
        repo = server.app.state.runtime.repository
        record = repo.get_branch_saved_revision(revision_id=revision_id)
        assert canonical_json(record.payload) == text
        expected = decode_prevalidated_calendar_sources(record.payload, run_id="run", branch_id="branch")
        def unexpected_decode(_source):
            pytest.fail("exact committed payload must hit original cache key")
        actual = projection.decoded_global_tour_source(repo, record, unexpected_decode)
        assert actual == expected
        actual[1].week.__dict__["week"] = -1
        assert projection.decoded_global_tour_source(repo, record, unexpected_decode) == expected
        view = inspect(server)
    with ApiServer(database_url=f"sqlite:///{db}") as reopened:
        assert inspect(reopened) == view

    fixture = tmp_path / "actual-committed-payload.json"
    fixture.write_bytes(text.encode("ascii"))
    root = Path(__file__).resolve().parents[2]
    results = []
    for mode in ("a", "b", "b", "a", "a", "b"):
        out = subprocess.check_output(
            [sys.executable, str(root / "scripts/benchmark_committed_identity_experiment04c.py"),
             "--input", str(fixture), "--variant", mode],
            cwd=root, env={**os.environ, "PYTHONHASHSEED": "0"},
            text=True, timeout=60,
        )
        results.append(json.loads(out.strip().splitlines()[-1]))
    assert len({r["input_sha256"] for r in results}) == 1
    assert all(r["result"] == [identity[0], *identity[1][:2], identity[1][2].hex()] for r in results)
    summary = {}
    for mode in ("a", "b"):
        group = [r for r in results if r["variant"] == mode]
        summary[mode] = {
            "wall_s": median(median(t[0] for t in r["times_wall_cpu_s"]) for r in group),
            "cpu_s": median(median(t[1] for t in r["times_wall_cpu_s"]) for r in group),
            "peak_rss_kib": median(r["peak_rss_kib"] for r in group),
        }
    with capsys.disabled():
        print("EXPERIMENT04C_IDENTITY_AB " + json.dumps(
            {"summary": summary, "runs": results}, sort_keys=True), flush=True)
