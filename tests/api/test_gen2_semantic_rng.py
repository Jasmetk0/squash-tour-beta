"""Experimental native weekly development using real Admin endpoints and SQLite."""

from contextlib import contextmanager
import json
import subprocess
from threading import Thread
import time
from uuid import UUID

import pytest
import uvicorn

from beta_engine.api import gen2_admin
from beta_engine.domain.players.calendar_sporting_week import DEVELOPMENT_RNG_V2
from beta_engine.experiment_gen2.internal import configure_internal_runtime
from tests.api.test_saved_revision_history_api import _free_port
from tests.support.gen2_http import call, invoke, run_cli
from tests.support.gen2_native import NativeCareer, NativeTour
from tests.support.gen2_reviewed_campaign import ReviewedCampaign, WINDOWS, advance_to


@contextmanager
def _serve(career, monkeypatch, revision_band, branch=None):
    configure_internal_runtime()
    pointer = branch or career.source
    app = gen2_admin.create_gen2_admin_app(career.database, career.run, pointer)
    next_revision = iter(range(revision_band, revision_band + 100))
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    with monkeypatch.context() as patch:
        # Change only the real ID issuer, never a saved row or verifier.
        patch.setattr(gen2_admin, "uuid4", lambda: UUID(int=next(next_revision), version=4))
        thread = Thread(target=server.run, daemon=True)
        thread.start()
        try:
            until = time.monotonic() + 40
            while not server.started and thread.is_alive() and time.monotonic() < until:
                time.sleep(0.02)
            assert server.started and call("GET", base + "/health", 200)["engine"] == "gen2"
            yield NativeTour(base + career.route(branch), None), app.state.gen2
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            assert not thread.is_alive()


def _create(path, campaign, *, v2, wrong_confirmation=False):
    path.mkdir()
    source = path / "category.json"
    source.write_text(json.dumps(campaign.category()), encoding="utf-8")
    database = path / "career.sqlite"
    args = (
        "create", database, "--name", campaign.scenario.name, "--world", "official_fax_world",
        "--players", campaign.population, "--seed", campaign.scenario.seed,
        "--year", campaign.scenario.year, "--edition-package", source,
    )
    preview = run_cli(*args)
    assert "development_rng" not in preview["command"]
    if v2:
        args += ("--experimental-semantic-development-rng",)
        reviewed = run_cli(*args)
        assert reviewed["command"]["development_rng"] == DEVELOPMENT_RNG_V2
        if wrong_confirmation:
            failed = subprocess.run(
                invoke(*args, "--confirm", preview["preview_fingerprint"]),
                capture_output=True, text=True, timeout=120,
            )
            assert failed.returncode == 2 and "Creation inputs changed" in failed.stderr
            assert not database.exists()
        preview = reviewed
    return NativeCareer(database, run_cli(*args, "--confirm", preview["preview_fingerprint"]))


def _players(runtime):
    return tuple((p.player_id, p.attributes, p.current_form, p.long_term_fatigue) for p in runtime.cp.players)


def _transition(tour, label, *, seed=231):
    reviewed = tour.review("transition", label, seed=seed)
    result = tour.execute(reviewed)
    assert tour.execute(reviewed) == result
    view = tour.save()
    assert tour.execute(reviewed) == result
    assert tour.execute({**reviewed, "command": {**reviewed["command"], "seed": seed + 1}}, expected=409)
    assert tour.view() == view
    return view


def _matches(played):
    # Sporting projection only: authenticated records may legitimately bind
    # a different Saved predecessor or audit event, as does each receipt.
    return tuple(sorted(
        (eid, r["match_id"], r["rally_count"], r["winner_player_id"])
        for eid, rows in played.items() for r in rows
    ))


def _sporting_contributions(view):
    return {pid: [{key: value for key, value in row.items() if key != "source_fingerprint"}
                  for row in rows] for pid, rows in view["contributions"].items()}


@pytest.mark.smoke
def test_semantic_rng_saved_identity_restore_fork_retry_and_explicit_seed(tmp_path, monkeypatch):
    campaign = ReviewedCampaign(population=64, windows=WINDOWS[:2])
    careers = [_create(tmp_path / name, campaign, v2=True, wrong_confirmation=i == 0)
               for i, name in enumerate(("a", "b"))]
    assert careers[0].opening == careers[1].opening
    independent = []
    after_close = []
    for i, career in enumerate(careers):
        with _serve(career, monkeypatch, 1000 * (i + 1)) as (tour, runtime):
            assert runtime.state.policies[0].development.policy_id == DEVELOPMENT_RNG_V2
            window = campaign.windows[0]
            advance_to(tour, window.season, window.week - 2)
            fields = window.approve(tour)
            matches = _matches(window.play(tour))
            assert len(matches) == 12
            close = tour.view()["saved_head_revision_id"]
            finished = _transition(tour, "publish")
            independent.append((fields, matches, _players(runtime), _sporting_contributions(finished)))
            after_close.append((close, finished["saved_head_revision_id"], finished["checkpoint_fingerprint"]))
        assert career.audit()["head"] == finished["saved_head_revision_id"]

    assert independent[0] == independent[1]
    assert all(a != b for a, b in zip(after_close[0], after_close[1], strict=True))

    career = careers[0]
    close, finished_id, _ = after_close[0]
    with _serve(career, monkeypatch, 4000) as (tour, _):
        assert tour.view()["saved_head_revision_id"] == finished_id
        before = tour.revision(finished_id)
        assert before["is_branch_head"]
        tour.restore(close)
    # The reusable internal Fork helper takes the NEW fork revision ID and
    # branches from clean HEAD. This HEAD is now the authenticated Restore.
    career.fork(branch="semantic-proof", revision="semantic-rng-fork-root")
    with _serve(career, monkeypatch, 3000, branch="semantic-proof") as (tour, runtime):
        forked = _transition(tour, "publish")["saved_head_revision_id"]
        assert _players(runtime) == independent[0][2]
    assert career.audit(branch="semantic-proof")["head"] == forked

    with _serve(career, monkeypatch, 5000) as (tour, runtime):
        restored = _transition(tour, "publish-after-restore")
        assert restored["saved_head_revision_id"] != finished_id
        assert _players(runtime) == independent[0][2]
        assert tour.revision(finished_id) == {**before, "is_branch_head": False}
        # The same real restored sporting input, with an explicit alternative
        # seed, must not become a fixed or dead random stream.
        tour.restore(close)
        changed = _transition(tour, "publish-alternative-seed", seed=232)
        assert _players(runtime) != independent[0][2]
        assert tour.revision(finished_id) == {**before, "is_branch_head": False}
    assert career.audit()["head"] == changed["saved_head_revision_id"]
