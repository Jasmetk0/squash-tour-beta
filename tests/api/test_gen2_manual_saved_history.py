"""Real clean, historical and nested manual operations through local HTTP and SQLite."""

from contextlib import closing

import pytest

from beta_engine.api.gen2_manual_admin import manual_branch_verified, manual_directory
from beta_engine.experiment_gen2 import manual_history
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.managed_registry import ManagedOpen, ManagedRun
from beta_engine.experiment_gen2.native_empty import ManualRuntime, create_empty
from tests.api.test_gen2_empty_standalone import _review, _save
from tests.api.test_gen2_manual_roster import add, match_data
from tests.application.test_standalone_match_acceptance import _player
from tests.support.gen2_http import call, serve
from tests.support.gen2_native import NativeCareer


def _url(base, career, branch=None):
    return f"{base}/admin/runs/{career.run}/branches/{branch or career.source}/standalone-match"


def _fork(url, target, key, name):
    command = {"command_id": key, "display_name": name, "target_revision_id": target}
    plan = call("POST", url + "/fork/preview", 200, command)
    return {"command": plan["command"], "expected_preview_fingerprint": plan["preview_fingerprint"],
            "explicit_confirmation": True}


def _history(url):
    return call("GET", url + "/saved-revisions", 200)["saved_revisions"]


def _restore(url, target, command_id):
    plan = call("GET", f"{url}/saved-revisions/{target}/restore-preflight", 200)
    return f"{url}/saved-revisions/{target}/restore", {**plan["review"], "command_id": command_id,
                                                      "explicit_confirmation": True}


def _create(path, name):
    plan = create_empty(path, name=name)
    return NativeCareer(path, create_empty(path, name=name, confirmation=plan["preview_fingerprint"]))


def _check_nested_save(career, pointer, roster):
    marker = career.audit(branch=pointer)
    selected = roster["saved_head_revision_id"]
    assert marker["steps"] == 2 and marker["head"] != selected
    with serve(career.database, *career.owner(pointer)) as (base, _):
        url = _url(base, career, pointer)
        start = call("GET", url, 200)
        assert (start["saved_head_revision_id"], start["saved_head_root"]) == (selected, roster["saved_head_root"])
        cmd = _review(url, start, "play-exhibition", "nested-play", match_data("A", "B", 73))
        receipt = call("POST", url + "/execute", 201, cmd)
        assert receipt["saved_head_revision_id"] == selected
    with closing(career.sqlite()) as db:
        rows = db.execute("SELECT base_root FROM l5_drafts WHERE branch_id=?", (pointer,)).fetchall()
        assert rows == [(marker["root"],)]

    with serve(career.database, *career.owner(pointer)) as (base, _):
        url = _url(base, career, pointer)
        assert call("POST", url + "/execute", 201, cmd) == receipt
        pending = call("GET", url, 200)
        assert pending["draft_version"] == 1
        after, _ = _save(url, pending)
        last = _history(url)[-1]
        assert last["parent_revision_id"] == selected and last["parent_root"] == roster["saved_head_root"]
        assert last["revision_branch_id"] == pointer and last["is_branch_head"]
    with closing(L5Store(career.database, run_id=career.run)) as store:
        head = store.branch_head(career.run, pointer)
        assert head == (after["saved_head_revision_id"], after["saved_head_root"])
        header = store.read_header(career.run, *head)
        assert (header["parent_revision_id"], header["parent_root"]) == (marker["head"], marker["root"])
    assert career.audit(branch=pointer)["steps"] == 3


@pytest.mark.smoke
def test_manual_restore_and_nested_forks_share_old_saved_history_on_real_restart(tmp_path):
    career = _create(tmp_path / "synthetic-historical-manual.sqlite", "Manual branches test")
    a, b = [_player(ident, name, technique=technique).model_dump(mode="json") for ident, name, technique in
            (("A", "A Original", 82), ("B", "B Original", 74))]

    with serve(career.database, *career.owner()) as (base, _):
        url = _url(base, career)
        initial = call("GET", url, 200)
        draft = add(url, initial, "add-player", a, "add-A")
        call("GET", f"{url}/saved-revisions/{career.root}/restore-preflight", 409)
        call("POST", url + "/fork/preview", 409, {
            "display_name": "Timeline 2", "command_id": "dirty", "target_revision_id": career.root,
        })
        draft = add(url, draft, "add-player", b, "add-B")
        roster, _ = _save(url, draft)
        legacy = _review(url, roster, "simulate", "legacy", match_data("A", "B"))
        call("POST", url + "/execute", 201, legacy)
        original, _ = _save(url, call("GET", url, 200))
        original_id = original["saved_head_revision_id"]
        saved_roster = roster["saved_head_revision_id"]
        original_detail = call("GET", url + "/matches/manual-exhibition-1", 200)
        assert original_detail["match"]["result"]["rally_log"]["events"]

        fork = _fork(url, original_id, "branch-one", "Timeline 2")
        call("POST", url + "/fork/execute", 409, {**fork, "explicit_confirmation": False})
        main_history = _history(url)
        assert [x["revision_id"] for x in main_history] == [career.root, saved_roster, original_id]
        with closing(career.sqlite()) as db:
            before_blobs = db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()
            original_bytes = db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (original_id,)).fetchone()
        branch = call("POST", url + "/fork/execute", 201, fork)
        with closing(career.sqlite()) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == before_blobs
        child = branch["branch_id"]
        assert [branch["revision_id"], branch["root"]] == [original_id, original["saved_head_root"]]
        assert call("GET", url, 200) == original
        assert _history(url) == main_history
        call("POST", url + "/fork/preview", 409, {**fork["command"], "command_id": "other"})

        stale_url, stale = _restore(url, career.root, "stale-restore")
        continued = _review(url, original, "play-exhibition", "play-v2", match_data("A", "B", 88))
        call("POST", url + "/execute", 201, continued)
        played, _ = _save(url, call("GET", url, 200))
        played_id = played["saved_head_revision_id"]
        call("POST", stale_url, 409, stale)
        restore_url, reviewed = _restore(url, saved_roster, "main-restore")
        call("POST", restore_url, 409, {**reviewed, "explicit_confirmation": False})
        restore = call("POST", restore_url, 201, reviewed)
        assert restore["safety_checkpoint"]["saved_revision_id"] == played_id
        assert restore["safety_checkpoint"]["root"] == played["saved_head_root"]
        rewind = call("GET", url, 200)
        assert rewind["saved"] == roster["saved"] == rewind["draft"] and rewind["requires_versioned_actions"]
        assert rewind["draft_version"] == 0
        call("GET", url + "/matches/manual-exhibition-1", 404)
        assert [row["revision_id"] for row in _history(url)] == [
            career.root, saved_roster, original_id, played_id, restore["revision_id"],
        ]
        # Lost replies remain idempotent after either history edit.
        assert call("POST", url + "/fork/execute", 201, fork) == branch
        assert call("POST", restore_url, 201, reviewed) == restore

    with serve(career.database, *career.owner(child)) as (base, _):
        url = _url(base, career, child)
        start = call("GET", url, 200)
        assert start["saved_head_revision_id"] == original_id and start["saved"] == original["saved"]
        assert start["requires_versioned_actions"]
        assert [row["revision_id"] for row in _history(url)] == [career.root, saved_roster, original_id]
        assert all(row["is_shared_revision"] for row in _history(url))
        call("GET", f"{url}/saved-revisions/{played_id}", 409)
        call("GET", f"{url}/saved-revisions/{played_id}/restore-preflight", 409)
        assert call("GET", url + "/matches/manual-exhibition-1", 200)["match"] == original_detail["match"]

        alternate_url, alternate_reviewed = _restore(url, saved_roster, "child-restore")
        copied = call("POST", alternate_url, 201, alternate_reviewed)
        assert copied["safety_checkpoint"]["saved_revision_id"] == original_id
        assert call("GET", url, 200)["draft"] == roster["saved"]
        # The exact same command id as another Branch stays child-scoped.
        queued = _review(url, call("GET", url, 200), "play-exhibition", "play-v2", match_data("B", "A", 44))
        call("POST", url + "/execute", 201, queued)

    with serve(career.database, *career.owner(child)) as (base, _):
        url = _url(base, career, child)
        pending = call("GET", url, 200)
        assert pending["draft_version"] == 1 and pending["draft"]["matches"][0]["player_a_id"] == "B"
        child_match = pending["draft"]["match"]["match_id"]
        assert child_match != played["saved"]["match"]["match_id"]
        child_saved, _ = _save(url, pending)
        nested = _fork(url, saved_roster, "grandchild", "Custom timeline")
        another = _fork(url, original_id, "another", "Timeline 3")
        grandchildren = [call("POST", url + "/fork/execute", 201, command) for command in (nested, another)]
        grandchild = grandchildren[0]["branch_id"]
        assert child_saved["saved_head_revision_id"] != original_id

    opened = ManagedOpen(ManagedRun(career.run, career.source, "Manual branches test", None), career.database,
                         (career.database.stat().st_dev, career.database.stat().st_ino))
    directory = manual_directory(opened)
    assert directory["suggested_display_name"] == "Timeline 4"
    assert not manual_branch_verified(opened, "unowned")
    for value in (child, grandchild, grandchildren[1]["branch_id"]):
        assert manual_branch_verified(opened, value)
    chart = {row["branch_id"]: row for row in directory["branches"]}
    assert chart[grandchild]["parent_branch_id"] == child
    assert chart[grandchild]["from_revision_id"] == saved_roster
    assert chart[grandchild]["saved_head_revision_id"] == saved_roster

    with serve(career.database, *career.owner(grandchild)) as (base, _):
        url = _url(base, career, grandchild)
        assert call("GET", url, 200)["saved"] == roster["saved"]
        assert [row["revision_id"] for row in _history(url)] == [career.root, saved_roster]
        call("GET", url + "/matches/" + child_match, 404)
        discarded = grandchildren[1]["branch_id"]
        with closing(career.sqlite()) as db:
            pointer = db.execute("SELECT head_revision_id FROM l5_branches WHERE branch_id=?", (discarded,)).fetchone()[0]
        call("GET", f"{url}/saved-revisions/{pointer}", 409)
        call("GET", f"{url}/saved-revisions/{original_id}/restore-preflight", 409)

    with serve(career.database, *career.owner()) as (base, _):
        url = _url(base, career)
        assert call("GET", url, 200) == rewind
        assert call("POST", url + "/fork/execute", 201, fork) == branch
        assert call("POST", f"{url}/saved-revisions/{saved_roster}/restore", 201, reviewed) == restore
        call("POST", f"{url}/saved-revisions/{saved_roster}/restore", 409, {
            **reviewed, "expected_review_fingerprint": "0" * 64,
        })

    assert career.audit()["steps"] == 4
    assert career.audit(branch=child)["steps"] == 4
    _check_nested_save(career, grandchild, roster)

    with closing(career.sqlite()) as db:
        assert db.execute("SELECT header FROM l5_revisions WHERE revision_id=?", (original_id,)).fetchone() == original_bytes
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    with closing(L5Store(career.database, run_id=career.run)) as store:
        bound = store.branch_head(career.run, career.source)
        checkpoint = manual_history.digest(restore["safety_checkpoint"])
        store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (checkpoint,))
        with pytest.raises(G2IntegrityError, match="Restore provenance"):
            ManualRuntime(store, career.run, career.source)
        assert store.branch_head(career.run, career.source) == bound
        assert ManualRuntime(store, career.run, child).view() == child_saved


def test_fork_with_unchanged_source_head_still_cannot_race_for_the_same_exact_name(tmp_path):
    career = _create(tmp_path / "synthetic-fork-race.sqlite", "Manual fork race")
    transitions = (
        manual_history.ManualForkCommand(command_id="first", target_revision_id=career.root,
                                         display_name="Timeline 2"),
        manual_history.ManualForkCommand(command_id="second", target_revision_id=career.root,
                                         display_name="Timeline 2"),
    )
    with (closing(L5Store(career.database, run_id=career.run)) as a,
          closing(L5Store(career.database, run_id=career.run)) as b):
        one, two = (ManualRuntime(store, career.run, career.source) for store in (a, b))
        first_preview = one.fork_preview(transitions[0])
        second_preview = two.fork_preview(transitions[1])
        first = manual_history.ManualForkCommit(command=transitions[0], explicit_confirmation=True,
                                               expected_preview_fingerprint=first_preview["preview_fingerprint"])
        second = manual_history.ManualForkCommit(command=transitions[1], explicit_confirmation=True,
                                                expected_preview_fingerprint=second_preview["preview_fingerprint"])
        one.fork_execute(first)
        with pytest.raises(G2ConflictError, match="reopen"):
            two.fork_execute(second)
        fresh = ManualRuntime(b, career.run, career.source)
        with pytest.raises(G2ConflictError, match="already in use"):
            fresh.fork_execute(second)
        assert fresh.head == one.head
        assert b.db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (2,)
