"""Persist proposals as partial Calendar documents, then recover with only the Run DB."""

import multiprocessing
import os
from dataclasses import replace

import pytest

from tests.api.test_calendar_tour_flow import edition, inspect
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_synthetic_squash_calendar import OFFSET
from tests.api.test_synthetic_squash_entry import (
    FIRST, SECOND, _check_cut, _check_draw, _check_storage_boundary, _opening, _reject_newer_snapshot,
)
from tests.support.synthetic_squash_entry import bind_at_publication, saved_inputs
from tests.support.synthetic_squash_midseason import _tour_evidence
from tests.support.synthetic_squash_packages import CATEGORY, SERIES
from tests.support.synthetic_squash_plan import (
    _check_delta, _replay_one, preview_plan, read_plan, require_next_week,
)
from tests.support.synthetic_squash_season import (
    BRANCH, PACKAGES, apply_package, get, history_rows, package_confirmation, post,
    saved_packages, transition,
)
from tests.support.synthetic_squash_timing import position
from tests.support.synthetic_squash_transfer import DESTINATION
from tests.support.synthetic_squash_updates import _save


@pytest.mark.pr_critical
@pytest.mark.parametrize("count,season,week", [
    (0, 0, 5), (1, 0, 4), (1, 1, 5), (2, 0, 7), (3, 0, 8), (4, 0, 8),
])
def test_review_rejects_skipped_repeated_late_or_other_season(count, season, week):
    with pytest.raises(ValueError, match="next synthetic plan week|already has both"):
        require_next_week(count, position(OFFSET, week, season))


@pytest.mark.pr_critical
def test_delta_requires_a_single_new_item_and_exact_saved_version(tmp_path):
    path = tmp_path / "delta.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        category = CATEGORY.document({"discipline": "mens_singles"})
        series = SERIES.document({"name": "Synthetic Cup"}, CATEGORY.reference)
        prior = saved_packages(server, apply_package(server, category))
        head = DESTINATION.save(server, DESTINATION.review(server, series))
        saved = saved_packages(server, head)
        before = _dump(path)
        _check_delta(prior, saved, series)
        with pytest.raises(ValueError, match="one addition"):
            _check_delta(saved, saved, series)
        with pytest.raises(ValueError, match="Unexpected source"):
            _check_delta(prior, saved, category)
        with pytest.raises(ValueError, match="Earlier package versions"):
            _check_delta(prior.model_copy(update={"package_versions": ()}), saved, series)
        changed = SERIES.document({"name": "Other Cup"}, CATEGORY.reference)
        with pytest.raises(ValueError, match="direct successor"):
            _check_delta(prior, saved, changed)
        assert _dump(path) == before


def _confirm(server, path, players):
    before = _dump(path)
    preview = preview_plan(server, players)
    request = package_confirmation(
        {"document": preview["document"]}, preview, preview["preview_fingerprint"],
    )
    url = server.base_url + PACKAGES + "/confirm"
    bad = {**request, "expected_preview_fingerprint": "0" * 64}
    assert "stale" in post(url, bad, 409)["detail"]
    assert _dump(path) == before
    applied = post(url, request, 200)
    assert not applied["already_applied"]
    return request, applied


def _check_retry(server, path, request, applied):
    after = _dump(path)
    url = server.base_url + PACKAGES + "/confirm"
    assert post(url, request, 200) == {**applied, "already_applied": True}
    stale = {**request, "command_id": "retry-" + str(request["document"]["source_version"])}
    assert "stale" in post(url, stale, 409)["detail"]
    assert _dump(path) == after


def _write(server, path, players):
    view = inspect(server)
    prior = view["saved_head_revision_id"]
    history = history_rows(server, prior)
    request, applied = _confirm(server, path, players)
    assert get(server.base_url + BRANCH + "/saved-revisions")["saved_head_revision_id"] == prior
    head = _save(server, applied["draft_version"])
    assert history_rows(server, head)[:-1] == history
    assert _tour_evidence(inspect(server)) == _tour_evidence(view)
    _check_retry(server, path, request, applied)
    print("SAMPLE_PLAN_SAVE", request["document"]["source_version"], prior, head, flush=True)


def _restore(server, path, count):
    before = _dump(path)
    plan, (head, inputs) = read_plan(server)
    assert len(plan.documents) == count
    assert len(plan.rows) == (2, 5, 6, 6)[count - 1]
    assert (plan.ranking is None) == (count == 1)
    assert (plan.field is not None) == (count == 4)
    opening = plan.documents[0].entities[0].payload
    assert set(opening) == {"window", "players"} and opening["window"] == "main"
    assert _dump(path) == before
    print("SAMPLE_PLAN_RESTORE", inputs[1].week.week, head, plan.parent, flush=True)
    return plan


def _start(server, path):
    view = _opening(server)
    _write(server, path, [p["player_id"] for p in view["players"][4:]])


def _main(server, path):
    plan = _restore(server, path, 1)
    edition(server, FIRST.key, size=4)
    view = transition(server, inspect(server), 0, 5)
    ranking = bind_at_publication(saved_inputs(server, view["saved_head_revision_id"]))
    rows = ranking.ranking_snapshot.rows
    assert [r.points for r in rows] == [120, 60, 30, 30, 0, 0]
    assert {r.player_id for r in rows[4:]} == {r.player_id for r in plan.rows}
    _write(server, path, [r.player_id for r in rows[1:4]])


def _qualifying(server, path):
    plan = _restore(server, path, 2)
    transition(server, inspect(server), 0, 6)
    before = _dump(path)
    with pytest.raises(ValueError, match="already proposed"):
        preview_plan(server, [plan.rows[0].player_id])
    assert _dump(path) == before
    _write(server, path, [plan.ranking.ranking_snapshot.rows[0].player_id])


def _draw(server, path):
    plan = _restore(server, path, 3)
    transition(server, inspect(server), 0, 7)
    before = _dump(path)
    with pytest.raises(ValueError, match="does not accept selections"):
        preview_plan(server, [plan.rows[0].player_id])
    assert _dump(path) == before
    _write(server, path, ())


def _reject_changed_draw(server, plan):
    previous = replace(plan, documents=plan.documents[:-1], field=None)
    changed = plan.documents[-1].model_copy(deep=True)
    source = saved_inputs(server, changed.provenance["source_revision"])
    changed.entities[0].payload["brackets"]["main"]["slots"].reverse()
    with pytest.raises(ValueError, match="Plan differs"):
        _replay_one(server, previous, changed, source)


def _verify(server, path):
    plan = _restore(server, path, 4)
    before = _dump(path)
    _check_cut(plan.rows, plan.field, plan.ranking)
    proof = _check_draw(plan.ranking, plan.field)
    _check_storage_boundary(server, plan.ranking)
    _reject_changed_draw(server, plan)
    with pytest.raises(ValueError, match="already has both"):
        preview_plan(server, ())
    assert _dump(path) == before
    print("SAMPLE_PLAN_DRAW", plan.parent, proof, flush=True)
    return plan


def _play_control(server, path):
    _verify(server, path)
    edition(server, SECOND.key, size=4)
    transition(server, inspect(server), 0, 8)


def _after_publication(server, path):
    plan = _verify(server, path)
    before = _dump(path)
    _reject_newer_snapshot(server, inspect(server), plan.ranking, plan.field)
    assert _dump(path) == before


def _phase(path, step):
    phases = (_start, _main, _qualifying, _draw, _play_control, _after_publication)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        phases[step](server, path)
    assert not server.thread.is_alive()


@pytest.mark.smoke
@pytest.mark.long_season
def test_proposals_and_both_brackets_recover_from_only_the_saved_run(tmp_path):
    context = multiprocessing.get_context("spawn")
    pids = []
    for step in range(6):
        child = context.Process(target=_phase, args=(tmp_path / "review.sqlite", step))
        child.start()
        child.join()
        assert child.exitcode == 0, (step, child.exitcode)
        pids.append(child.pid)
        child.close()
    assert len(set(pids)) == 6 and os.getpid() not in pids
    print("SAMPLE_PLAN_PASS", pids, flush=True)
