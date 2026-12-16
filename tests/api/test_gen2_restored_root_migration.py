"""Small generated Saved-v2 Run: real stock Restore -> Gen II migration -> play.

No external checkpoint or player data is used. This covers the shared migration
contract across a restored lifecycle boundary, not the native-only FAX authority.
"""
from contextlib import closing
from hashlib import file_digest
import json
import sqlite3
import subprocess

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.saved_v2_store import FORMAT
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_population_sporting_checkpoint import restore
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer

pytestmark = pytest.mark.smoke
OWNER = ("--run", "run", "--branch", "branch")
KEYS = (
    "calendar_tour_authority", "calendar_player_sporting_checkpoint",
    "player_health_state", "player_lifecycle",
)


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _owned_hashes(repository, head):
    row = repository.get_branch_saved_revision(revision_id=head)
    assert row.run_id == "run" and row.branch_id == "branch"
    assert repository.verify_branch_saved_revision_hash(revision_id=head)
    return row.content_hash, {key: canonical_hash(row.payload["content"][key]) for key in KEYS}


def test_migrate_restored_saved_v2_lifecycle_and_play(tmp_path, monkeypatch):
    # All data is generated in this isolated test from ordinary public fixture code.
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source = tmp_path / "restored-stock.sqlite"
    gen2 = tmp_path / "new-gen2.sqlite"
    reference = tmp_path / "stock-reference.sqlite"
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        repository = ready(stock, 52, population=8)
        before = inspect(stock)
        start = before["saved_head_revision_id"]
        assert before["saved"] and len(before["players"]) == 8
        assert before["state"]["week"]["week"] == 4
        initial_hashes = _owned_hashes(repository, start)

        # Real six matches, ranking contributions and a lifecycle boundary.
        for name in ("future-semifinals", "future-finals"):
            execute(stock, command(inspect(stock), "next-slot", name=name))
            save_tour(stock)
        for eid in ("parallel-a", "parallel-b"):
            execute(stock, command(inspect(stock), "confirm-result",
                                   name=eid + ":future-confirm", edition_id=eid))
            save_tour(stock)
        execute(stock, command(inspect(stock), "transition", name="future-publish"))
        future = save_tour(stock)["revision_id"]
        after = inspect(stock)
        assert after["state"]["week"]["week"] == 5
        assert sorted(row["points"] for row in after["state"]["rankings"][-1]["rows"]) == [
            30, 30, 30, 30, 60, 60, 100, 100,
        ]
        future_hashes = _owned_hashes(repository, future)
        assert future_hashes[1]["player_lifecycle"] != initial_hashes[1]["player_lifecycle"]

        restored_head = restore(stock, start)["revision_id"]
        revision = repository.get_branch_saved_revision(revision_id=restored_head)
        assert revision.kind == "branch_restore" and revision.parent_revision_id == future
        assert restored_head not in {start, future}
        assert _owned_hashes(repository, restored_head)[1] == initial_hashes[1]
        assert _owned_hashes(repository, start) == initial_hashes
        assert _owned_hashes(repository, future) == future_hashes
        restored = inspect(stock)
        assert restored["saved"] and restored["sporting_saved"]
        assert restored["saved_head_revision_id"] == restored_head
        assert restored["checkpoint_fingerprint"] == before["checkpoint_fingerprint"]
        assert restored["state"]["week"]["week"] == 4
        assert restored["next_slot"]["remaining"] == 4

    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute(
            "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'"
        ).fetchone() == (FORMAT,)
    copy_database(source, reference)
    original = _digest(source)

    # Same actual post-Restore command and Saved owner on the stock reference.
    with ApiServer(database_url=f"sqlite:///{reference}") as stock:
        view = inspect(stock)
        assert view["saved_head_revision_id"] == restored_head
        expected, _ = execute(stock, command(view, "next-slot", name="after-restore-first-slot"))
        assert expected["impact"]["selected_match_ids"]
        expected_checkpoint = inspect(stock)["checkpoint_fingerprint"]

    # Real migration authenticates the complete Saved-v2 history, including
    # future history preceding the branch_restore child, without changing source.
    subprocess.run(invoke("migrate", source, gen2, *OWNER, "--saved-head", restored_head),
                   check=True, timeout=120)
    assert _digest(source) == original

    with serve(gen2, *OWNER) as (base, health):
        assert health["engine"] == "gen2"
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved"] and current["sporting_saved"]
        assert current["saved_head_revision_id"] == restored_head
        assert current["checkpoint_fingerprint"] == restored["checkpoint_fingerprint"]
        assert current["next_slot"]["remaining"] == 4
        cmd = command(current, "next-slot", name="after-restore-first-slot")
        preview = call("POST", url + "/preview", 200, cmd)
        reviewed = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True}
        result = call("POST", url + "/execute", 201, reviewed)
        assert result == expected
        live = call("GET", url, 200)
        assert live["checkpoint_fingerprint"] == expected_checkpoint and not live["saved"]
        head = gen2_save(url, live)

    with serve(gen2, *OWNER) as (base, _):
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved"] and current["saved_head_revision_id"] == head
        assert current["checkpoint_fingerprint"] == expected_checkpoint
        assert call("POST", url + "/execute", 201, reviewed) == expected
    audit = subprocess.run(invoke("audit", gen2, *OWNER), check=True, capture_output=True,
                           text=True, timeout=120)
    report = json.loads(audit.stdout)
    assert report["started_at"] == restored_head and report["head"] == head
    assert report["anchor"] == "not-used" and report["steps"] == 1 and report["revisions"] == 1
    assert _digest(source) == original
    print("RESTORED_V2_GEN2_SHARED_CONTRACT_PASS", report["steps"], report["revisions"], flush=True)
