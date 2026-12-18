"""Existing private checkpoint transport carries a one-branch manual Restore."""

from contextlib import closing

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.manual_history import (
    ManualForkCommand,
    ManualForkCommit,
    ManualRestoreCommit,
    digest,
)
from beta_engine.experiment_gen2.native_empty import ManualRuntime
from tests.api.test_gen2_checkpoint_portability import archive_scope, checkpoint
from tests.api.test_gen2_empty_standalone import _review, _save
from tests.api.test_gen2_manual_roster import add, match_data
from tests.api.test_gen2_manual_saved_history import _create, _url
from tests.application.test_standalone_match_acceptance import _player
from tests.support.gen2_http import call, run_cli, serve


@pytest.mark.smoke
def test_existing_transport_reconstructs_clean_manual_restore_but_refuses_multi_branch(tmp_path):
    source_dir = tmp_path / "source"
    source_dir.mkdir()
    career = _create(source_dir / "career.sqlite", "Manual Restore archive boundary")
    a, b = [_player(ident, f"Player {ident}", technique=71).model_dump(mode="json") for ident in ("A", "B")]

    with serve(career.database, *career.owner()) as (base, _):
        url = _url(base, career)
        draft = add(url, call("GET", url, 200), "add-roster-player", a, "author-A")
        draft = add(url, draft, "add-roster-player", b, "author-B")
        roster, _ = _save(url, draft)
        target = roster["saved_head_revision_id"]
        approval = _review(url, roster, "play-exhibition", "fixture", match_data("A", "B"))
        call("POST", url + "/execute", 201, approval)
        played, _ = _save(url, call("GET", url, 200))
        played_id = played["saved_head_revision_id"]
        original_match = played["saved"]["match"]["match_id"]
        restore_path = f"{url}/saved-revisions/{target}/restore"
        preview = call("GET", restore_path + "-preflight", 200)
        body = ManualRestoreCommit(command_id="restore-one", explicit_confirmation=True,
                                   **preview["review"]).model_dump(mode="json")
        receipt = call("POST", restore_path, 201, body)
        restored = call("GET", url, 200)
        assert restored["saved"] == roster["saved"] and restored["saved"]["matches"] == []

    archived = tmp_path / "known-safe-archive"
    recorded = checkpoint("create", career.database, archived, *archive_scope(career, restored))
    source_dir.rename(tmp_path / "hidden-original")
    assert not career.database.exists()
    destination = tmp_path / "verified-recovery.sqlite"
    recovered = checkpoint("restore", archived, destination, "--manifest-sha256", recorded["manifest_sha256"],
                           "--replay")
    assert recovered["replay"]["steps"] == 3 and recovered["replay"]["revisions"] == 3
    assert recovered["replay"]["root"] == restored["saved_head_root"]

    with serve(destination, *career.owner()) as (base, _):
        url = _url(base, career)
        assert call("GET", url, 200) == restored
        assert call("POST", f"{url}/saved-revisions/{target}/restore", 201, body) == receipt
        call("GET", url + f"/matches/{original_match}", 404)
        resumed = _review(url, restored, "play-exhibition", "after-reopen", match_data("B", "A", seed=17))
        call("POST", url + "/execute", 201, resumed)
        after, _ = _save(url, call("GET", url, 200))
        assert after["saved"]["match"]["result"]["rally_log"]["events"]

    replay = run_cli("audit", destination, *career.owner())
    assert replay["steps"] == 4 and replay["head"] == after["saved_head_revision_id"]
    with closing(L5Store(destination, run_id=career.run)) as store:
        runtime = ManualRuntime(store, career.run, career.source)
        marker = receipt["safety_checkpoint"]
        assert store.get_json(digest(marker)) == marker
        assert marker["saved_revision_id"] == played_id
        command = ManualForkCommand(command_id="branch", target_revision_id=played_id, display_name="Timeline 2")
        preview = runtime.fork_preview(command)
        runtime.fork_execute(ManualForkCommit(command=command, explicit_confirmation=True,
                             expected_preview_fingerprint=preview["preview_fingerprint"]))
    blocked = tmp_path / "must-not-publish"
    checkpoint("create", destination, blocked, *career.owner(), "--saved-head", replay["head"], "--root",
               replay["root"], error="Expected one L5 Branch at the specified Saved head and root")
    assert not blocked.exists()
