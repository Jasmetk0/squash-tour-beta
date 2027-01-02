"""Generated real HTTP/SQLite regressions for restored Saved-v2 -> Gen II.

Two independent boundaries use small synthetic Runs, never FAX checkpoints or
user data. Week Transition covers post-Restore execution and Save. Season
Transition covers signed completion, a later closed transition, and L5 Restore.
"""
from contextlib import closing
from hashlib import file_digest
import json
import sqlite3
import subprocess
import sys

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.saved_v2_store import FORMAT
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_population_sporting_checkpoint import restore
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, tour_url
from tests.api.test_gen2_internal import TOUR, call, gen2_save, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.gen2_http import with_history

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


def test_migrate_restored_saved_v2_and_publish_week(tmp_path, monkeypatch):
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

    # Independent stock reference for every post-Restore sporting boundary.
    operations = (
        ("next-slot", "after-restore-first-slot", None),
        ("next-slot", "after-restore-finals-slot", None),
        ("confirm-result", "after-restore-confirm-a", "parallel-a"),
        ("confirm-result", "after-restore-confirm-b", "parallel-b"),
        ("transition", "after-restore-publish", None),
    )
    expected = []
    with ApiServer(database_url=f"sqlite:///{reference}") as stock:
        view = inspect(stock)
        assert view["saved_head_revision_id"] == restored_head
        for action, name, edition_id in operations:
            result, _ = execute(stock, command(view, action, name=name, edition_id=edition_id))
            unsaved = inspect(stock)
            assert not unsaved["saved"]
            save_tour(stock)
            view = inspect(stock)
            expected.append((result, view))
        assert view["state"]["week"]["week"] == 5
        assert sorted(row["points"] for row in view["state"]["rankings"][-1]["rows"]) == [
            30, 30, 30, 30, 60, 60, 100, 100,
        ]
        for eid in ("parallel-a", "parallel-b"):
            assert len(view["edition_evidence"][eid]["matches"]) == 3

    # Real migration authenticates the complete Saved-v2 history, including
    # future history preceding the branch_restore child, without changing source.
    subprocess.run(invoke("migrate", source, gen2, *OWNER, "--saved-head", restored_head),
                   check=True, timeout=120)
    assert _digest(source) == original

    requests = []
    phases = (operations[:1], operations[1:])
    heads = []
    # The first Save and the completed week must survive separate server processes.
    for phase in phases:
        with serve(gen2, *OWNER) as (base, health):
            assert health["engine"] == "gen2"
            url = base + TOUR
            current = call("GET", url, 200)
            assert current["saved"] and current["sporting_saved"]
            if not heads:
                assert current["saved_head_revision_id"] == restored_head
                assert current["checkpoint_fingerprint"] == restored["checkpoint_fingerprint"]
                assert current["next_slot"]["remaining"] == 4
            else:
                assert current["saved_head_revision_id"] == heads[-1]
                _assert_sporting_parity(_opened(url, current), expected[len(heads) - 1][1])
                assert call("POST", url + "/execute", 201, requests[-1][0]) == requests[-1][1]
            for action, name, eid in phase:
                reference_result, reference_saved = expected[len(heads)]
                cmd = command(current, action, name=name, edition_id=eid)
                preview = call("POST", url + "/preview", 200, cmd)
                reviewed = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                            "explicit_confirmation": True}
                result = call("POST", url + "/execute", 201, reviewed)
                if not heads:
                    # Identical migrated root owner: the complete first receipt must match.
                    assert result == reference_result
                # Later Saved IDs belong to separate stores. Compare sporting data,
                # not the opaque command/receipt identity of the other store.
                live = call("GET", url, 200)
                assert not live["saved"]
                _assert_sporting_parity(_opened(url, live), reference_saved)
                head = gen2_save(url, live)
                assert head not in (restored_head, *heads)
                heads.append(head)
                requests.append((reviewed, result))
                current = call("GET", url, 200)
                assert current["saved_head_revision_id"] == head and current["saved"]
                _assert_sporting_parity(_opened(url, current), reference_saved)

    with serve(gen2, *OWNER) as (base, _):
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved"] and current["saved_head_revision_id"] == heads[-1]
        _assert_sporting_parity(_opened(url, current), expected[-1][1])
        for reviewed, result in requests:
            assert call("POST", url + "/execute", 201, reviewed) == result
        assert call("GET", url, 200) == current
    audit = subprocess.run(invoke("audit", gen2, *OWNER), check=True, capture_output=True,
                           text=True, timeout=120)
    report = json.loads(audit.stdout)
    assert report["started_at"] == restored_head and report["head"] == heads[-1]
    assert report["anchor"] == "not-used" and report["steps"] == len(operations)
    assert report["revisions"] == len(heads)
    assert _digest(source) == original
    print("RESTORED_V2_GEN2_WEEK_TRANSITION_PASS", report["steps"], report["revisions"],
          current["checkpoint_fingerprint"], flush=True)



def test_migrate_restored_saved_v2_and_publish_season(tmp_path, monkeypatch):
    # The complete receipt of the transition is compared with the stock engine. Reading on demand leaves it out.
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    source = tmp_path / "restored-stock.sqlite"
    gen2 = tmp_path / "new-gen2.sqlite"
    reference = tmp_path / "stock-reference.sqlite"
    with ApiServer(database_url=f"sqlite:///{source}") as stock:
        # W=4 is an existing supported short-clock test calendar, not a FAX Run.
        repository = ready(stock, 4, seasons=3, population=8)
        for name in ("terminal-semifinals", "terminal-finals"):
            execute(stock, command(inspect(stock), "next-slot", name=name))
            save_tour(stock)
        for eid in ("parallel-a", "parallel-b"):
            execute(stock, command(inspect(stock), "confirm-result",
                                   name=eid + ":terminal-confirm", edition_id=eid))
            save_tour(stock)
        terminal = inspect(stock)
        assert terminal["saved"] and len(terminal["players"]) == 8
        assert terminal["state"]["week"]["season_index"] == 0
        assert terminal["state"]["week"]["week"] == 4
        assert terminal["transition_blockers"] == ["season_transition_required"]
        assert terminal["season_transition_blockers"] == []
        assert terminal["saved_completed_seasons"] == []
        for eid in ("parallel-a", "parallel-b"):
            assert len(terminal["edition_evidence"][eid]["matches"]) == 3
        effective = {**terminal["state"]["week"], "season_index": 1, "week": 1}
        policy_data = {"effective_week": effective,
                       "ranking": {"policy_id": "incoming-best-12", "best_n": 12}}
        rejected = command(terminal, "policy", name="incoming-ranking-policy", data=policy_data)
        status, error = _request("POST", tour_url(stock) + "/preview", rejected)
        assert status == 409 and "policy edits" in error["detail"]["message"]
        before = inspect(stock)
        assert before == terminal
        start = before["saved_head_revision_id"]
        initial_hashes = _owned_hashes(repository, start)

        execute(stock, command(before, "season-transition", name="original-season-publish"))
        assert inspect(stock)["saved_completed_seasons"] == []
        future = save_tour(stock)["revision_id"]
        _assert_published_season(inspect(stock))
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
        assert restored["saved_completed_seasons"] == []
        _assert_sporting_parity(restored, before)

    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute(
            "SELECT storage_format FROM run_saved_storage_formats WHERE run_id='run'"
        ).fetchone() == (FORMAT,)
    copy_database(source, reference)
    original = _digest(source)

    # The reference publishes two transitions, without repeating any matches.
    with ApiServer(database_url=f"sqlite:///{reference}") as stock:
        view = inspect(stock)
        assert view["saved_head_revision_id"] == restored_head
        cmd = command(view, "season-transition", name="after-restore-season-publish")
        expected, _ = execute(stock, cmd)
        assert not inspect(stock)["saved"] and inspect(stock)["saved_completed_seasons"] == []
        save_tour(stock)
        expected_saved = inspect(stock)
        _assert_published_season(expected_saved)
        execute(stock, command(expected_saved, "transition", name="after-season-week-two"))
        pending = inspect(stock)
        assert not pending["saved"] and pending["saved_completed_seasons"] == [0]
        save_tour(stock)
        expected_week_two = inspect(stock)
        _assert_retained_season(expected_week_two)

    subprocess.run(invoke("migrate", source, gen2, *OWNER, "--saved-head", restored_head),
                   check=True, timeout=120)
    assert _digest(source) == original

    with serve(gen2, *OWNER) as (base, health):
        assert health["engine"] == "gen2"
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved"] and current["sporting_saved"]
        assert current["saved_head_revision_id"] == restored_head
        assert current["saved_completed_seasons"] == []
        _assert_sporting_parity(current, restored)
        rejected = command(current, "policy", name="incoming-ranking-policy", data=policy_data)
        call("POST", url + "/preview", 409, rejected)
        assert call("GET", url, 200) == current
        cmd = command(current, "season-transition", name="after-restore-season-publish")
        preview = call("POST", url + "/preview", 200, cmd)
        reviewed = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                    "explicit_confirmation": True}
        result = call("POST", url + "/execute", 201, reviewed)
        assert result == expected
        live = call("GET", url, 200)
        assert not live["saved"] and live["saved_completed_seasons"] == []
        _assert_sporting_parity(live, expected_saved)
        published_head = gen2_save(url, live)
        current = call("GET", url, 200)
        assert current["saved_head_revision_id"] == published_head != restored_head
        _assert_published_season(current)
        _assert_sporting_parity(current, expected_saved)

    with serve(gen2, *OWNER) as (base, _):
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved_head_revision_id"] == published_head
        _assert_published_season(current)
        _assert_sporting_parity(current, expected_saved)
        assert call("POST", url + "/execute", 201, reviewed) == result
        assert call("GET", url, 200) == current

        # A later transition must close the signed season transition, not lose
        # the completed-season archive when it leaves the hot Tour window.
        next_cmd = command(current, "transition", name="after-season-week-two")
        next_preview = call("POST", url + "/preview", 200, next_cmd)
        next_reviewed = {"command": next_cmd,
                         "expected_preview_fingerprint": next_preview["preview_fingerprint"],
                         "explicit_confirmation": True}
        next_result = call("POST", url + "/execute", 201, next_reviewed)
        live = call("GET", url, 200)
        assert not live["saved"] and live["saved_completed_seasons"] == [0]
        _assert_sporting_parity(live, expected_week_two)
        later_head = gen2_save(url, live)
        current = call("GET", url, 200)
        assert current["saved_head_revision_id"] == later_head
        assert later_head not in {published_head, restored_head}
        _assert_retained_season(current)
        _assert_sporting_parity(current, expected_week_two)
        assert call("POST", url + "/execute", 201, reviewed) == result

    # Cold process after the archive has moved out of the signed window.
    with serve(gen2, *OWNER) as (base, _):
        url = base + TOUR
        current = call("GET", url, 200)
        assert current["saved_head_revision_id"] == later_head
        _assert_retained_season(current)
        _assert_sporting_parity(current, expected_week_two)
        assert call("POST", url + "/execute", 201, reviewed) == result
        assert call("POST", url + "/execute", 201, next_reviewed) == next_result
        assert call("GET", url, 200) == current

    # L5's authenticated core Restore (not an HTTP Restore claim). The old
    # Signed season boundary and the saved policy/editions must reopen together.
    subprocess.run([sys.executable, "-c", _RESTORE, str(gen2), restored_head, later_head,
                    json.dumps(expected_saved["state"]["rankings"][-1])],
                   check=True, timeout=120)
    with serve(gen2, *OWNER) as (base, _):
        rolled_back = call("GET", base + TOUR, 200)
        assert rolled_back["saved"] and rolled_back["sporting_saved"]
        assert rolled_back["saved_head_revision_id"] == "restore-terminal-season"
        assert rolled_back["saved_completed_seasons"] == []
        assert rolled_back["state"]["week"]["season_index"] == 0
        assert rolled_back["state"]["week"]["week"] == 4
        _assert_sporting_parity(rolled_back, restored)

    audit = subprocess.run(invoke("audit", gen2, *OWNER), check=True, capture_output=True,
                           text=True, timeout=120)
    report = json.loads(audit.stdout)
    assert report["started_at"] == restored_head
    assert report["head"] == "restore-terminal-season"
    assert report["anchor"] == "not-used" and report["steps"] == 2
    assert report["revisions"] == 3  # two transition Saves and one Restore
    assert _digest(source) == original
    print("RESTORED_V2_GEN2_CLOSED_SEASON_PASS", report["steps"], report["revisions"],
          current["checkpoint_fingerprint"], flush=True)


def _assert_published_season(view):
    assert view["saved"] and view["sporting_saved"]
    assert view["state"]["week"]["season_index"] == 1
    assert view["state"]["week"]["week"] == 1
    assert view["saved_completed_seasons"] == [0]
    assert view["state"]["transitions"][-1]["public_event"]["kind"] == "season_transition_completed"
    ranking = view["state"]["rankings"][-1]
    assert ranking["policy"]["best_n"] == 15
    assert sorted(row["points"] for row in ranking["rows"]) == [30, 30, 30, 30, 60, 60, 100, 100]


def _assert_retained_season(view):
    assert view["saved"] and view["sporting_saved"]
    assert view["state"]["week"]["season_index"] == 1
    assert view["state"]["week"]["week"] == 2
    assert view["saved_completed_seasons"] == [0]
    assert view["state"]["transitions"][-1]["public_event"]["kind"] == "week_transition_completed"
    ranking = view["state"]["rankings"][-1]
    assert ranking["policy"]["best_n"] == 15
    assert sorted(row["points"] for row in ranking["rows"]) == [30, 30, 30, 30, 60, 60, 100, 100]


def _opened(url, view):
    """Gen II may only list finished tournaments, the stock engine always shows them."""
    return with_history(view, lambda query: call("GET", f"{url}/closed-history?{query}", 200))


def _assert_sporting_parity(actual, expected):
    # The checkpoint fingerprint includes the actual native sporting history.
    assert actual["checkpoint_fingerprint"] == expected["checkpoint_fingerprint"]
    assert actual["players"] == expected["players"]
    assert actual["edition_evidence"] == expected["edition_evidence"]
    assert actual["contributions"] == expected["contributions"]
    assert actual["state"]["week"] == expected["state"]["week"]
    # L5 may close old sequence elements; compare the current publications.
    for field in ("rankings", "transitions"):
        assert actual["state"][field][-1:] == expected["state"][field][-1:], field

_RESTORE = """
import json
import sys
from contextlib import closing
from beta_engine.experiment_gen2.internal import configure_internal_runtime
configure_internal_runtime()
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store
path, target, published, expected_ranking = sys.argv[1:]
with closing(L5Store(path, run_id="run")) as store:
    with closing(L5Runtime.open(store, "run", "branch")) as rt:
        assert rt.head_id == published
        # No mock retention or manual pointer edit: authenticate the actual
        # closed prefix and retrieve the real published ranking from history.
        command_id = "after-restore-season-publish"
        assert not any(t.command_id == command_id for t in rt.signed.transitions)
        closed = rt.closed["tour.transitions"].element_digests(store)
        season_rows = [store.get_json(d) for d in closed]
        matching = [r for r in season_rows if r["command_id"] == command_id]
        assert len(matching) == 1
        assert matching[0]["public_event"]["kind"] == "season_transition_completed"
        assert matching[0]["target_week"]["season_index"] == 1
        assert matching[0]["target_week"]["week"] == 1
        assert rt.history_receipt(command_id).command_id == command_id
        ordinal = rt.clock.ordinal(1, 1)
        ranking = rt.ranking_at(ordinal)
        assert ranking is not None
        assert ranking.model_dump(mode="json") == json.loads(expected_ranking)
        result = rt.restore(target, "restore-terminal-season")
        assert result["revision_id"] == "restore-terminal-season"
        assert not any(r.command_id == "after-restore-season-publish" for r in rt.state.receipts)
        assert rt.history_receipt("after-restore-season-publish") is None
        assert not any(r.command_id == "after-season-week-two" for r in rt.state.receipts)
        assert rt.history_receipt("after-season-week-two") is None
        assert rt.ranking_at(ordinal) is None
"""
