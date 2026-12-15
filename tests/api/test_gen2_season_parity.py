"""Saved v2 and L5/K-27 share a sporting contract through a real W6 rollover.

The long-clock archive, extension, storage and recovery gates remain independent.
Only the L5 Restore uses the runtime directly. The pilot has no HTTP Restore.
"""

import json
import sqlite3
import subprocess
from contextlib import closing

import pytest

from tests.api.gen2_season_pair import (
    IDENTITY,
    ReplayCounts,
    TourOperation,
    advance,
    assert_parity,
    audit_replay,
    heads,
    play_to_boundary,
    prepare_pair,
    reject,
    reopen,
    servers,
    verify_history,
    views,
)
from tests.api.gen2_season_ranking import (
    check_publication,
    check_republished,
    check_saved_evidence,
    ranking_chain,
)
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_gen2_internal import TOUR, call, invoke
from tests.api.test_saved_v2_long_seasons import (
    _assert_v2_storage,
    _in_fresh_process,
    _lineage,
)

pytestmark = pytest.mark.smoke


def _check_bad_source(tmp_path, source, head):
    damaged = tmp_path / "damaged.db"
    copy_database(source, damaged)
    # Corrupt only the declared length of a real ancestor, leaving HEAD intact.
    with closing(sqlite3.connect(damaged)) as db, db:
        (raw,) = db.execute("SELECT payload_json FROM branch_saved_revisions WHERE sequence = 1").fetchone()
        (prior,) = db.execute(
            "SELECT parent_revision_id FROM branch_saved_revisions WHERE revision_id = ?", (head,)
        ).fetchone()
        assert prior and prior != head
        envelope = json.loads(raw)
        envelope["saved_v2"]["chars"] += 1
        changed = db.execute(
            "UPDATE branch_saved_revisions SET payload_json = ? WHERE sequence = 1",
            (json.dumps(envelope, sort_keys=True, separators=(",", ":")),),
        ).rowcount
        assert changed == 1
    for database, revision, message in (
        (source, prior, "exact clean Saved Run/Branch head"),
        (damaged, head, "v2 Saved size differs from its envelope"),
    ):
        target = tmp_path / "must-not-publish.db"
        failed = subprocess.run(
            invoke("migrate", database, target, *IDENTITY, "--saved-head", revision),
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        assert failed.returncode and message in failed.stderr, failed.stderr
        assert not target.exists() and not target.is_symlink()


def _restore_l5(database, previous, target):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(database, run_id="run")) as store,
        closing(L5Runtime.open(store, "run", "branch")) as runtime,
    ):
        original = runtime.ancestors()
        assert original[0][0] == previous
        with pytest.raises(ValueError, match="not an authenticated ancestor"):
            runtime.restore("missing-revision", "invalid-restore")
        assert runtime.ancestors() == original
        assert store.branch_head("run", "branch") == original[0]
        restored = runtime.restore(target, "restored-week-5")
        assert runtime.ancestors() == [(restored["revision_id"], restored["root"]), *original]
        assert runtime.header["change_summary"]["target_saved_revision_id"] == target
        assert runtime.header["change_summary"]["previous_head_revision_id"] == previous
        assert store.branch_head("run", "branch") == (restored["revision_id"], restored["root"])
        return restored["revision_id"]


def _restore_v2(url, previous, target):
    restore = url.removesuffix(TOUR) + f"/run-containers/run/branches/branch/saved-revisions/{target}/restore"
    preflight = call("GET", restore + "-preflight", 200)
    assert preflight["can_restore"] and preflight["saved_head_revision_id"] == previous
    request = {
        "expected_head_saved_revision_id": previous,
        "expected_draft_version": preflight["draft_version"],
        "expected_current_viewer_branch_id": "branch",
        "explicit_confirmation": True,
    }
    receipt = call("POST", restore, 201, request)
    assert receipt["safety_checkpoint"]["saved_revision_id"] == previous
    assert (
        receipt["safety_checkpoint"]["restore_saved_revision_id"] == receipt["saved_revision"]["revision_id"]
    )
    assert call("POST", restore, 409, request)["detail"]["code"] == "saved_revision_restore_version_conflict"
    assert receipt["saved_revision"]["parent_revision_id"] == previous
    assert receipt["target_saved_revision_id"] == target
    return receipt["saved_revision"]["revision_id"]


def _retry_after_restart(urls, target, boundary, reopened):
    # The W5 receipt sits in the authenticated L5 prefix by the next season.
    assert "s-0-w5" not in {r["command_id"] for r in reopened[1]["state"]["receipts"]}
    for url, week5, step, current in zip(urls, target, boundary, reopened, strict=True):
        assert call("POST", url + "/execute", 201, step.request) == step.result
        historical = week5["state"]["receipts"][-1]
        assert historical["command_id"] == "s-0-w5"
        request = historical["request"]
        assert call("POST", url + "/execute", 201, request) == historical["result"]
        assert call("GET", url, 200) == current
        cmd = request["command"]
        forged = dict(request, command=dict(cmd, seed=cmd["seed"] + 1))
        assert "different payload" in reject(url, "execute", forged, current)


def _restart_and_restore(pair, target, boundary, completed):
    with servers(pair) as urls:
        reopened = reopen(urls, completed)
        _retry_after_restart(urls, target, boundary, reopened)
        stock = _restore_v2(urls[0], heads(completed)[0], heads(target)[0])
    ledger = _in_fresh_process(_restore_l5, pair.ledger, heads(completed)[1], heads(target)[1])
    versions = {
        "rollover": [view["draft_version"] for view in completed],
        "restarted": [view["draft_version"] for view in reopened],
    }
    return stock, ledger, versions


def _compare_restored(restored, target):
    assert_parity(*restored)
    for actual, expected in zip(restored, target, strict=True):
        assert actual["saved"] and actual["saved_completed_seasons"] == []
        for key in ("checkpoint_fingerprint", "tour_fingerprint", "state"):
            assert actual[key] == expected[key], key
        assert actual["edition_evidence"] == expected["edition_evidence"]
        assert actual["contributions"] == expected["contributions"]
        check_saved_evidence(expected, actual)


def _continue_from_week5(pair, target, new_heads, completed):
    with servers(pair) as urls:
        restored = views(urls)
        assert heads(restored) == new_heads
        _compare_restored(restored, target)
        steps = advance(urls, restored, TourOperation("transition", "after-v2-restore"))
        check_publication(restored, steps, "after-v2-restore", {"season_index": 0, "week": 6})
        final = tuple(step.saved for step in steps)
        assert final[1]["state"]["week"]["week"] == 6
        assert final[1]["edition_evidence"] == target[1]["edition_evidence"]
    with servers(pair) as urls:
        reopened = reopen(urls, final)
        check_republished(target, reopened, completed)
    return final


def _check_preserved_revisions(pair, preserved, stock, final):
    lineage = _lineage(pair.stock)
    revisions, _ = _assert_v2_storage(pair.stock)
    assert revisions == len(lineage) == len(preserved) + 2
    assert lineage[:-2] == preserved
    assert [row[0] for row in lineage[-2:]] == [stock, heads(final)[0]]
    return revisions


def test_saved_v2_and_l5_agree_through_rollover_restore_and_replay(tmp_path):
    pair, initial = prepare_pair(tmp_path)
    root = initial["saved_head_revision_id"]
    _check_bad_source(tmp_path, pair.stock, root)
    with servers(pair) as urls:
        target, boundary = play_to_boundary(urls, initial)
    completed = tuple(step.saved for step in boundary)
    preserved = _lineage(pair.stock)
    assert preserved[-1][0] == heads(completed)[0] and preserved[-3][0] == heads(target)[0]
    proof = verify_history(pair, completed)
    assert proof["closed_seasons"] == [0] and proof["life_health_weeks"] == 7

    stock, ledger, versions = _restart_and_restore(pair, target, boundary, completed)
    final = _continue_from_week5(pair, target, (stock, ledger), completed)
    revisions = _check_preserved_revisions(pair, preserved, stock, final)
    continued = verify_history(pair, final)
    assert continued["closed_seasons"] == [] and continued["life_health_weeks"] == 6
    report = audit_replay(pair, root, heads(final)[1], ReplayCounts(steps=8, revisions=9))
    output = {
        "seed_sha256": pair.seed_sha256,
        "rollover": proof,
        "continued": continued,
        "replay": report,
        "saved_v2_revisions": revisions,
        "draft_versions": versions,
        "ranking_chain": ranking_chain(target, completed, final),
    }
    print("GEN2_SEASON_PARITY " + json.dumps(output, sort_keys=True))
