"""One synthetic W52 season across three independent API processes."""

import json
import multiprocessing
import os

import pytest

from tests.api.test_calendar_initial_pool_preview import url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.synthetic_squash_packages import CLOCK, edition_request, season_setup, world_document
from tests.support.synthetic_squash_season import (
    GENERATION, apply_package, close_season, closed_evidence, play_season,
    post, saved_packages,
)


@pytest.mark.pr_critical
def test_geography_import_without_identity_stops_only_generation(tmp_path):
    path = tmp_path / "geography.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        head = apply_package(server, world_document(with_identity=False))
        before = _dump(path)
        error = post(url(server), GENERATION, 409)
        assert "no materialized player identity config" in error["detail"]["message"]
        assert _dump(path) == before
        saved_packages(server, head)
        print("SAMPLE_NO_IDENTITY", error["detail"], flush=True)


@pytest.mark.pr_critical
def test_setup_is_reproducible_and_clock_conversion_is_never_implicit(tmp_path):
    source = season_setup()
    assert source.source_fingerprint == season_setup().source_fingerprint
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'clock.sqlite'}") as server:
        state = saved_packages(server, apply_package(server, source))
        with pytest.raises(ValueError, match="Calendar mismatch"):
            edition_request(state, {**CLOCK.to_metadata(), "season_start_year_week": 2})


def _phase(directory, step):
    path = directory / "season.sqlite"
    if step:
        assert path.is_file() and path.stat().st_size
        before = json.loads((directory / f"{step - 1}.json").read_text(encoding="utf-8"))
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        if step == 0:
            proof = play_season(server)
        elif step == 1:
            proof = close_season(server, before)
        else:
            proof = closed_evidence(server)
            assert proof == before
    assert not server.thread.is_alive()
    (directory / f"{step}.json").write_text(json.dumps(proof), encoding="utf-8")
    print("SAMPLE_PROCESS", step, os.getpid(), json.dumps(proof, sort_keys=True), flush=True)


@pytest.mark.smoke
@pytest.mark.long_season
def test_synthetic_mens_professional_season_w52(tmp_path):
    context = multiprocessing.get_context("spawn")
    pids = []
    for step in range(3):
        child = context.Process(target=_phase, args=(tmp_path, step))
        child.start()
        child.join()
        assert child.exitcode == 0, (step, child.exitcode)
        pids.append(child.pid)
        child.close()
    assert len(set(pids)) == 3
    print("SAMPLE_W52_PASS", pids, flush=True)
