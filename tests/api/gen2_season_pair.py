"""One real W6 Saved v2 start, then independent standard and internal Admin processes."""

import json
import sqlite3
import subprocess
from contextlib import closing, contextmanager
from hashlib import file_digest
from pathlib import Path
from typing import NamedTuple

import pytest

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db import saved_v2_store
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from tests.api.gen2_season_awards import (
    EDITIONS,
    check_awards,
    check_first_publication_order,
    check_rallies,
)
from tests.api.gen2_season_ranking import (
    check_award_sources,
    check_confirmation,
    check_publication,
    check_saved_evidence,
    check_unconfirmed,
)
from tests.api.test_calendar_global_slots import copy_database, ready
from tests.api.test_calendar_tour_flow import command, inspect
from tests.api.test_gen2_internal import TOUR, call, invoke, serve
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_saved_v2_long_seasons import _in_fresh_process

IDENTITY = ("--run", "run", "--branch", "branch")


class Databases(NamedTuple):
    stock: Path
    ledger: Path
    seed: Path
    seed_sha256: str


class TourOperation(NamedTuple):
    action: str
    name: str
    edition: str | None = None


class ReplayCounts(NamedTuple):
    steps: int
    revisions: int


class Step(NamedTuple):
    preview: dict
    request: dict
    result: dict
    saved: dict


def _digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def prepare_pair(directory):
    if not __debug__:
        raise RuntimeError("Run parity checks with Python assertions enabled")
    live, seed = directory / "live.db", directory / "seed.db"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
        admin = ApiServer(database_url=f"sqlite:///{live}")
        try:
            with admin:
                ready(admin, 6, seasons=3)
                initial = inspect(admin)
        finally:
            admin.app.state.runtime.repository._engine.dispose()
    assert initial["saved"] and len(initial["players"]) == 8
    assert initial["state"]["schema_version"] == "calendar_tour_authority.v5"
    assert initial["run_calendar"]["weeks_per_year"] == 6
    assert initial["state"]["week"] == {"season_index": 0, "week": 4, "calendar": initial["run_calendar"]}
    copy_database(live, seed)
    with closing(sqlite3.connect(seed)) as db:
        assert db.execute("SELECT run_id, storage_format FROM run_saved_storage_formats").fetchall() == [
            ("run", "saved_v2.rope.1")
        ]
        rows = db.execute("SELECT payload_json FROM branch_saved_revisions").fetchall()
        assert rows and all(text.startswith(saved_v2_store.ENVELOPE_PREFIX) for (text,) in rows)
    pair = Databases(directory / "saved-v2.db", directory / "l5.db", seed, _digest(seed))
    copy_database(seed, pair.stock)
    head = initial["saved_head_revision_id"]
    result = subprocess.run(
        invoke("migrate", seed, pair.ledger, *IDENTITY, "--saved-head", head),
        timeout=120,
        check=True,
        text=True,
        stdout=subprocess.PIPE,
    )
    assert json.loads(result.stdout)["revision_id"] == head
    assert _digest(seed) == pair.seed_sha256
    return pair, initial


@contextmanager
def servers(pair):
    with (
        serve(pair.stock, "--engine", "gen1") as (one, _),
        serve(pair.ledger, *IDENTITY) as (two, health),
    ):
        assert health["engine"] == "gen2"
        yield one + TOUR, two + TOUR


def views(urls):
    return tuple(call("GET", url, 200) for url in urls)


def assert_parity(stock, ledger):
    # HEAD ids, draft versions and Tour digests belong to the respective stores.
    # K-24 must retain the actual complete checkpoint digest, including closed events.
    for key in (
        "schema_version",
        "run_id",
        "branch_id",
        "run_calendar",
        "saved",
        "sporting_saved",
        "checkpoint_fingerprint",
        "players",
        "groups",
        "next_slot",
        "edition_evidence",
        "can_initialize",
        "post_birth_competition_supported",
        "contributions",
        "saved_completed_seasons",
        "transition_blockers",
        "season_transition_blockers",
    ):
        assert stock[key] == ledger[key], key
    original, window = stock["state"], ledger["state"]
    for key in (
        "schema_version",
        "run_id",
        "branch_id",
        "week",
        "checkpoint_fingerprint",
        "lifecycle_fingerprint",
        "policies",
        "slot_cursor",
        "competition_root_tour",
        "competition_root_saved_head",
    ):
        assert original[key] == window[key], key
    # Both active editions must remain visible up to closure. The L5 window
    # must always expose the current ranking and the latest transition.
    assert window["transitions"] and window["rankings"]
    assert window["rankings"][-1]["week"] == {
        "season_index": window["week"]["season_index"],
        "week": window["week"]["week"],
    }
    if (window["week"]["season_index"], window["week"]["week"]) == (0, 4):
        assert len(window["editions"]) == 2
    for key in ("rankings", "transitions", "editions"):
        current = window[key]
        assert original[key][len(original[key]) - len(current) :] == current, key


def reject(url, endpoint, request, unchanged):
    conflict = call("POST", url + "/" + endpoint, 409, request)
    assert conflict["detail"]["code"] == "calendar_tour_conflict"
    assert call("GET", url, 200) == unchanged
    return conflict["detail"]["message"]


def _save(url, draft, *, challenge):
    body = {
        "expected_draft_version": draft["draft_version"],
        "expected_calendar_tour_fingerprint": draft["tour_fingerprint"],
    }
    if challenge:
        reject(url, "save", dict(body, expected_draft_version=draft["draft_version"] - 1), draft)
        reject(url, "save", dict(body, expected_calendar_tour_fingerprint="0" * 64), draft)
    receipt = call("POST", url + "/save", 201, body)
    assert receipt["schema_version"] == "calendar_tour_save_receipt.v1"
    assert len(json.dumps(receipt)) < 16000
    revision = receipt["saved_revision"]
    assert "payload" not in revision
    assert (revision["run_id"], revision["branch_id"]) == ("run", "branch")
    assert revision["parent_revision_id"] == draft["saved_head_revision_id"], "Save returned the wrong parent"
    assert revision["revision_id"] != revision["parent_revision_id"]
    assert receipt["working_draft"]["base_saved_revision_id"] == revision["revision_id"]
    assert receipt["working_draft"]["status"] == "clean"
    saved = call("GET", url, 200)
    assert saved["saved"] and saved["sporting_saved"]
    assert saved["saved_head_revision_id"] == revision["revision_id"]
    assert saved["draft_version"] == receipt["working_draft"]["draft_version"]
    for key in ("checkpoint_fingerprint", "tour_fingerprint", "state", "edition_evidence", "contributions"):
        assert saved[key] == draft[key], key
    check_saved_evidence(draft, saved)
    return saved


def _reject_stale_head(url, request, before, stale_head):
    # Keep the valid preview token, command ID and both current fingerprints.
    command = request["command"]
    assert stale_head and stale_head != command["expected_saved_head"] == before["saved_head_revision_id"]
    stale = dict(command, expected_saved_head=stale_head)
    reason = "Source HEAD or sporting/Tour input changed; Save and review again"
    assert reject(url, "preview", stale, before) == reason
    assert reject(url, "execute", dict(request, command=stale), before) == reason


def commit(url, before, operation: TourOperation, *, stale_head=None):
    action, name, edition = operation
    cmd = command(before, action, name=name, edition_id=edition)
    preview = call("POST", url + "/preview", 200, cmd)
    assert preview["command"] == cmd
    request = {
        "command": cmd,
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    }
    if stale_head is not None:
        _reject_stale_head(url, request, before, stale_head)
    challenge = action == "season-transition"
    if challenge:
        reject(url, "execute", dict(request, expected_preview_fingerprint="0" * 64), before)
    reply = call("POST", url + "/execute?include_inspection=true", 201, request)
    assert reply["schema_version"] == "calendar_tour_execution_inspection.v1"
    result, draft = reply["result"], reply["inspection"]
    assert draft["state"]["receipts"][-1] == {"command_id": name, "request": request, "result": result}
    assert result["command_id"] == name and result["action"] == action
    assert result["manual_save_required"] is True
    assert preview["impact"] == (result if action == "confirm-result" else result["impact"])
    assert not draft["saved"] and draft["saved_head_revision_id"] == before["saved_head_revision_id"]
    assert draft["saved_completed_seasons"] == before["saved_completed_seasons"]
    if action == "transition":
        assert call("POST", url + "/execute", 201, request) == result
    assert call("GET", url, 200) == draft
    return Step(preview, request, result, _save(url, draft, challenge=challenge))


def advance(urls, current, operation: TourOperation, *, previous=None):
    prior = heads(previous) if previous is not None else (None, None)
    left, right = (
        commit(url, view, operation, stale_head=stale)
        for url, view, stale in zip(urls, current, prior, strict=True)
    )
    for key in ("schema_version", "run_id", "branch_id", "week", "edition", "impact"):
        assert left.preview[key] == right.preview[key], key
    assert left.result == right.result
    assert_parity(left.saved, right.saved)
    return left, right


def reject_preview(urls, current, action):
    for url, view in zip(urls, current, strict=True):
        reject(url, "preview", command(view, action, name="blocked-" + action), view)


def _points(view, status):
    contributions = view["contributions"]
    assert len(contributions) == 8
    assert all(len(rows) == 1 and rows[0]["status"] == status for rows in contributions.values())
    assert (
        sorted(rows[0]["main_points"] for rows in contributions.values()) == [30] * 4 + [60] * 2 + [100] * 2
    )
    check_awards(view, status)


def _play_slots(urls, start):
    current = start
    for index, count in ((1, 4), (2, 2)):
        previous = start if index == 2 else None
        steps = advance(
            urls, current, TourOperation("next-slot", f"parallel-a-slot-{index}"), previous=previous
        )
        check_unconfirmed(current, steps)
        result = steps[0].result
        assert result["slot"] == current[0]["next_slot"]["number"]
        assert result["match_ids"] == steps[0].preview["impact"]["selected_match_ids"]
        assert len(result["match_ids"]) == result["completed"] == count and result["remaining"] == 0
        current = tuple(step.saved for step in steps)
    assert current[1]["next_slot"] is None
    assert {eid: len(row["matches"]) for eid, row in current[1]["edition_evidence"].items()} == {
        "parallel-a": 3,
        "parallel-b": 3,
    }
    assert all(
        match["rally_count"] > 0
        for row in current[1]["edition_evidence"].values()
        for match in row["matches"]
    )
    return current


def _publish_results(urls, current):
    evidence = current[1]["edition_evidence"]
    for eid in EDITIONS:
        steps = advance(urls, current, TourOperation("confirm-result", eid + ":confirm", eid))
        check_confirmation(current, steps, eid)
        current = tuple(step.saved for step in steps)
    _points(current[1], "awaiting_activation")
    assert current[1]["state"]["rankings"][-1]["rows"] == []

    publication = advance(urls, current, TourOperation("transition", "s-0-w5"))
    check_publication(current, publication, "s-0-w5", {"season_index": 0, "week": 5})
    week5 = tuple(step.saved for step in publication)
    assert evidence == current[1]["edition_evidence"] == week5[1]["edition_evidence"]
    _points(week5[1], "counted")
    check_first_publication_order(current[1], week5[1])
    assert week5[1]["state"]["week"]["week"] == 5
    rows = week5[1]["state"]["rankings"][-1]["rows"]
    assert sorted(row["points"] for row in rows) == [30] * 4 + [60] * 2 + [100] * 2
    return week5


def play_to_boundary(urls, initial):
    start = views(urls)
    assert start[0] == initial
    assert start[1]["saved_head_revision_id"] == initial["saved_head_revision_id"]
    assert_parity(*start)
    reject_preview(urls, start, "transition")
    week5 = _publish_results(urls, _play_slots(urls, start))
    reject_preview(urls, week5, "season-transition")
    following = advance(urls, week5, TourOperation("transition", "s-0-w6"))
    check_publication(week5, following, "s-0-w6", {"season_index": 0, "week": 6})
    week6 = tuple(step.saved for step in following)
    assert week6[1]["transition_blockers"] == ["season_transition_required"]
    assert week6[1]["state"]["week"]["week"] == 6
    reject_preview(urls, week6, "transition")
    boundary = advance(urls, week6, TourOperation("season-transition", "season-end-0"), previous=week5)
    check_publication(week6, boundary, "season-end-0", {"season_index": 1, "week": 1})
    final = boundary[1].saved
    assert final["edition_evidence"] == week6[1]["edition_evidence"] == week5[1]["edition_evidence"]
    assert final["saved_completed_seasons"] == [0]
    assert boundary[1].preview["impact"]["target_week"] == final["state"]["week"]
    assert final["state"]["rankings"][-1]["policy"]["best_n"] == 15
    assert final["state"]["week"] == {"season_index": 1, "week": 1, "calendar": final["run_calendar"]}
    assert final["state"]["transitions"][-1]["public_event"]["kind"] == "season_transition_completed"
    return week5, boundary


def _v2_content(database, head):
    with closing(sqlite3.connect(database)) as db:
        revision, raw = db.execute(
            "SELECT r.revision_id, r.payload_json FROM run_branches b "
            "JOIN branch_saved_revisions r ON r.revision_id=b.saved_head_revision_id "
            "WHERE b.run_id='run' AND b.branch_id='branch'"
        ).fetchone()
        assert revision == head
        return json.loads(saved_v2_store.read_payload(db, "run", raw))["content"]


def _verify_checkpoint(runtime, content, edition_evidence):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    cp = content["calendar_player_sporting_checkpoint"]
    assert cp["state"]["schema_version"] == "calendar_sporting_checkpoint.v13"
    report = audit_checkpoint(runtime.store, "run", runtime.head_id, runtime.head_root)
    assert report["fingerprint"] == canonical_hash(cp["state"]) == cp["fingerprint"]
    assert report["events"] == len(cp["state"]["events"])
    matches = [m for event in cp["state"]["events"] for m in event.get("accepted", ())]
    assert len(matches) == len({m["match_id"] for m in matches}) == 6
    for match in matches:
        # Full replay inputs, rallies, results and provenance, beyond UI evidence.
        assert runtime.match_detail(match["match_id"]).model_dump(mode="json") == match
    check_rallies(matches, edition_evidence)
    editions = content["calendar_tour_authority"]["state"]["editions"]
    check_award_sources(cp["state"]["events"], editions, edition_evidence)
    return report, len(matches)


def _verify_life_and_health(runtime, content):
    life = content["player_lifecycle"]["states"]
    health = content["player_health_state"]["states"]
    assert len(life) == len(health) == runtime.cp.week.ordinal + 1
    for ordinal, expected in enumerate(zip(life, health, strict=True)):
        pair = runtime.history_at(ordinal)
        assert tuple(state.model_dump(mode="json") for state in pair) == expected, ordinal
    return len(life)


def _verify_indexed_records(runtime, state):
    assert len(state["editions"]) == 2
    for edition in state["editions"]:
        assert runtime.history_edition(edition["edition"]["edition_id"]).model_dump(mode="json") == edition
    for expected in state["rankings"]:
        week = expected["week"]
        ordinal = runtime.clock.ordinal(week["season_index"], week["week"])
        assert runtime.ranking_at(ordinal).model_dump(mode="json") == expected, ordinal


def _complete(runtime, key):
    closed = runtime.closed["tour." + key].element_digests(runtime.store)
    return [runtime.store.get_json(digest) for digest in closed] + [
        row.model_dump(mode="json") for row in getattr(runtime.state, key)
    ]


def _verify_lineage(runtime, state):
    for key in ("editions", "rankings"):
        assert _complete(runtime, key) == state[key], key
    # Each receipt contains storage-specific Save identities and request
    # fingerprints. Check the full result and ordering of every command.
    receipts = _complete(runtime, "receipts")
    for stock, ledger in zip(state["receipts"], receipts, strict=True):
        assert stock["command_id"] == ledger["command_id"]
        assert stock["result"] == ledger["result"], stock["command_id"]
    transitions = _complete(runtime, "transitions")
    assert transitions == state["transitions"]
    return len(receipts), transitions


def _verify_records(runtime, content, edition_evidence):
    report, matches = _verify_checkpoint(runtime, content, edition_evidence)
    weeks = _verify_life_and_health(runtime, content)
    state = content["calendar_tour_authority"]["state"]
    _verify_indexed_records(runtime, state)
    receipts, transitions = _verify_lineage(runtime, state)
    return {
        "checkpoint": report["fingerprint"],
        "events": report["events"],
        "receipts": receipts,
        "matches": matches,
        "life_health_weeks": weeks,
        "rankings": len(state["rankings"]),
        "closed_seasons": [
            t["completed_week"]["season_index"]
            for t in transitions
            if t["public_event"]["kind"] == "season_transition_completed"
        ],
    }


def _persisted_history(pair, expected, edition_evidence):
    """Run in a fresh interpreter, with the production K-27 profile loaded first."""
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with (
        closing(L5Store(pair.ledger, run_id="run")) as store,
        closing(L5Runtime.open(store, "run", "branch")) as runtime,
    ):
        assert dict(store.db.execute("SELECT key, value FROM l5_meta"))["format"] == "g2.ledger.l5.v1"
        assert runtime.head_id == expected[1] and not runtime.pending
        assert runtime.summary["closing_policy"] == "g2.l5.closing.k27.v1"
        return _verify_records(runtime, _v2_content(pair.stock, expected[0]), edition_evidence)


def heads(current):
    return tuple(view["saved_head_revision_id"] for view in current)


def verify_history(pair, expected):
    assert _digest(pair.seed) == pair.seed_sha256
    assert expected[0]["edition_evidence"] == expected[1]["edition_evidence"]
    proof = _in_fresh_process(_persisted_history, pair, heads(expected), expected[0]["edition_evidence"])
    assert (
        proof["checkpoint"] == expected[0]["checkpoint_fingerprint"] == expected[1]["checkpoint_fingerprint"]
    )
    return proof


def audit_replay(pair, root, head, expected: ReplayCounts):
    steps, revisions = expected
    replay = subprocess.run(
        invoke("audit", pair.ledger, *IDENTITY),
        check=True,
        stdout=subprocess.PIPE,
        text=True,
        timeout=120,
    )
    report = json.loads(replay.stdout)
    assert report["anchor"] == "not-used" and report["started_at"] == root
    assert report["head"] == head
    assert report["steps"] == steps and report["revisions"] == revisions
    return report


def reopen(urls, saved):
    """Cold inspection must reproduce every field, including the correct local draft version."""
    stock, ledger = views(urls)
    assert stock == saved[0]
    # L5Runtime._load_head starts its in-process draft counter at zero.
    assert saved[1]["draft_version"] > 0
    assert ledger["draft_version"] == 0
    assert ledger == {**saved[1], "draft_version": 0}
    check_saved_evidence(saved[0], stock)
    check_saved_evidence(saved[1], ledger)
    return stock, ledger
