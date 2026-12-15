"""One-shot Gen II migration/HTTP parity probe for the actual failed FAX W4 artifact.

No writes to the original source or sporting commands. This proves the migration
boundary and read contracts only; a continuation/replay test is a separate step.
"""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.parse import urlencode

from beta_engine.application.fax_opening_history import following_plan
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from beta_engine.experiment_gen2.internal import migrate
from beta_engine.infrastructure.db.saved_v2_store import read_payload
from tests.api.test_fax_native_following import (
    FOUR_WEEKS,
    _verified_publication,
    _verify_saved_edition,
)
from tests.api.test_fax_opening_competition import _verify_points
from tools.gen2_fax_w2 import request, serve

RUN = "run-eb71e16914134e059690d45d338cbcff"
BRANCH = "branch-6938b0a2ea924bdaa1a2af00300e9bfd"
HEAD = "saved-revision-474fda5efab743a6ac3193ffb26d34d9"
NEXT = ("FAX-ACCEPT-WT-005", "FAX-ACCEPT-WT-006")
BLOCKERS = {"saved_draw_required:" + eid for eid in NEXT}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_source(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        owner = db.execute(
            "SELECT b.saved_head_revision_id, d.base_revision_id, d.status, d.change_count "
            "FROM run_branches b JOIN branch_working_drafts d "
            "ON b.run_id=d.run_id AND b.branch_id=d.branch_id "
            "WHERE b.run_id=? AND b.branch_id=?", (RUN, BRANCH),
        ).fetchone()
        assert owner == (HEAD, HEAD, "clean", 0), owner
        (raw,) = db.execute(
            "SELECT payload_json FROM branch_saved_revisions "
            "WHERE run_id=? AND branch_id=? AND revision_id=?", (RUN, BRANCH, HEAD),
        ).fetchone()
        payload = json.loads(read_payload(db, RUN, raw))
        packages = load_saved_run_package_state(payload, run_id=RUN, branch_id=BRANCH)
        plan = following_plan(packages)
        # history-four ends here. A calendar obligation is NOT a frozen Draw
        # source; 005/006 only get approved fields in the separate history-seven fixture.
        assert plan is not None
        assert set(NEXT).isdisjoint(plan["editions"]), plan["editions"]
        print("SOURCE_APPROVED_DRAW_BOUNDARY", sorted(plan["editions"]), flush=True)
        return payload["content"]


def verify_reference(content, tables, weeks=FOUR_WEEKS, *, head=HEAD):
    state = content["calendar_tour_authority"]["state"]
    assert (state["week"]["season_index"], state["week"]["week"], state["slot_cursor"]) == (0, len(weeks) + 1, 0)
    assert len(state["transitions"]) == len(weeks)
    assert len(content["player_health_state"]["states"]) == len(weeks) + 1
    lifecycle = content["player_lifecycle"]["states"]
    assert len(lifecycle) == len(weeks) + 1
    assert len(lifecycle[0]["players"]) == 1000
    accepted = [
        m for slot in content["calendar_player_sporting_checkpoint"]["state"]["events"]
        for m in slot.get("accepted", ())
    ]
    matches = {m["match_id"]: m["result"] for m in accepted}
    assert len(matches) == len(accepted) == {3: 172, 5: 293}[len(weeks)]
    assert all(m["rally_log"]["events"] for m in matches.values())
    previous, all_awards, editions = {}, set(), {}
    for week, due in enumerate(weeks, 1):
        played = [_verify_saved_edition(state, matches, eid) for eid in due]
        official = state["rankings"][week]
        previous, retired = _verified_publication(
            official, lifecycle[week], all_awards, played, previous,
        )
        _verify_points({
            "week_one": state["rankings"][0], "official": official,
            "opening_finals_race": state["opening_finals_race"], "editions": played,
        }, tables, matches, week=week, retired=retired)
        editions.update((row["event_id"], row) for row in played)
    assert len(all_awards) == {3: 176, 5: 300}[len(weeks)]
    print("SOURCE_HISTORY_VERIFIED", head, len(matches), len(all_awards), flush=True)
    return state, matches, editions


def compare_sequence(runtime, name, reference):
    # Read the stored authenticated bodies, including the closed and live parts.
    # Do not compare just IDs, counts or current windows.
    digests = (
        runtime.closed[name].element_digests(runtime.store)
        + list(runtime.windows[name].digests)
    )
    assert len(digests) == len(reference), (name, len(digests), len(reference))
    for index, (key, expected) in enumerate(zip(digests, reference, strict=True)):
        actual = runtime.store.get_json(key)
        assert canonical_hash(actual) == canonical_hash(expected), (name, index)
    print("IDENTICAL_SEQUENCE", name, len(digests), flush=True)


def verify_ledger(target, content, state, *, run=RUN, branch=BRANCH, head=HEAD):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint, lineage
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, L5Store

    with closing(L5Store(target, run_id=run)) as store:
        with closing(L5Runtime.open(store, run, branch, semantic=True)) as runtime:
            assert runtime.head_id == head and not runtime.pending
            assert runtime.summary["facts"]["migrated_from"]["revision_id"] == head
            assert runtime.state.week.model_dump(mode="json") == state["week"]
            assert runtime.cp_fp == state["checkpoint_fingerprint"]
            assert runtime.cp.week.week == state["week"]["week"]
            for key in ("editions", "receipts", "rankings", "transitions"):
                compare_sequence(runtime, "tour." + key, state[key])
            cp = content["calendar_player_sporting_checkpoint"]["state"]
            compare_sequence(runtime, "cp.events", cp["events"])
            compare_sequence(runtime, "lifecycle.states", content["player_lifecycle"]["states"])
            compare_sequence(runtime, "health.states", content["player_health_state"]["states"])
            # v13 stores the current players in the last authenticated weekly
            # advance, not a serialized top-level players property.
            advance = cp["events"][-1]["advance"]
            assert advance["target_week"] == state["week"]
            assert canonical_hash([p.model_dump(mode="json") for p in runtime.cp.players]) == canonical_hash(advance["target_players"])
            print("GEN2_IDENTICAL_CURRENT_PLAYERS", len(advance["target_players"]), flush=True)
            assert lineage(store, run, branch) == [(head, runtime.head_root)]
            report = audit_checkpoint(store, run, head, runtime.head_root)
            assert report["fingerprint"] == state["checkpoint_fingerprint"]
            print("GEN2_CHECKPOINT_AUDIT", json.dumps(report), flush=True)
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)


def get(url, label):
    start = time.monotonic()
    value = request(url, 200)
    print("GEN2_HTTP_SECONDS", label, round(time.monotonic() - start, 3), flush=True)
    return value


def check_evidence(view, matches, editions, state):
    evidence = view["edition_evidence"]
    assert set(evidence) == set(editions), sorted(evidence)
    contributions = {
        (pid, row["edition_id"]): row
        for pid, rows in view["contributions"].items() for row in rows
    }
    assert len(contributions) == sum(map(len, view["contributions"].values())) == sum(len(e["stages"]) for e in editions.values())
    counted = {
        (row["player_id"], r["edition_id"])
        for row in state["rankings"][-1]["rows"] for r in row["counted_results"]
    }
    observed_matches = set()
    for eid, expected in editions.items():
        row = evidence[eid]
        found = {m["match_id"] for m in row["matches"]}
        wanted = {mid for mid in matches if mid.startswith(eid + ":")}
        assert found == wanted and len(found) == len(row["matches"])
        observed_matches.update(found)
        for match in row["matches"]:
            source = matches[match["match_id"]]
            for key in ("player_a_id", "player_b_id", "winner_player_id"):
                assert match[key] == source[key], (eid, match["match_id"], key)
            assert match["rally_count"] == len(source["rally_log"]["events"])
        awards = {a["player_id"]: a for a in expected["stages"]}
        assert set(awards) == {r["player_id"] for r in row["results"]}
        assert len(row["results"]) == len(awards)
        for result in row["results"]:
            pid = result["player_id"]
            award = awards[pid]
            assert result["edition_id"] == eid
            assert result["stage"] == award["reached_stage"]
            assert result["qualification_points"] + result["main_points"] == award["ranking_points_awarded"]
            contribution = contributions[pid, eid]
            assert contribution == {
                key: value for key, value in result.items() if key != "stage"
            } | {"status": "counted" if (pid, eid) in counted else "excluded_best_n"}
    assert observed_matches == set(matches)
    print("GEN2_HTTP_EVIDENCE", len(observed_matches), len(contributions), flush=True)


def check_position(view, state):
    assert view["saved"] and view["sporting_saved"]
    assert set(view["transition_blockers"]) == BLOCKERS, view["transition_blockers"]
    assert view["next_slot"] is None
    assert view["checkpoint_fingerprint"] == state["checkpoint_fingerprint"]


def verify_http(target, state, matches, editions):
    os.environ["SQUASH_GEN2_READ_V2"] = "1"
    start = time.monotonic()
    with serve(target, RUN, BRANCH) as base:
        print("GEN2_START_SECONDS", round(time.monotonic() - start, 3), flush=True)
        url = base + "/calendar-tour"
        active = get(url + "/v2/active", "active-cold")
        assert active["saved_head_revision_id"] == HEAD
        assert active["verification"] == "active_window_only"
        assert not active["complete_edition_history"]
        assert active["data"]["week"] == state["week"]
        assert active["data"]["closed_edition_count"] == len(editions)
        check_position({**active["data"], "checkpoint_fingerprint": active["checkpoint_fingerprint"]}, state)
        leaders = [{k: row.get(k) for k in ("player_id", "rank", "points")}
                   for row in state["rankings"][-1]["rows"][:20]]
        assert active["data"]["leaders"] == leaders
        query = urlencode({"snapshot": active["snapshot"]})
        verified = get(url + "/v2/verified?" + query, "verified-cold")
        assert verified["saved_head_revision_id"] == HEAD and verified["complete_edition_history"]
        assert not verified["full_replay_performed"]
        check_position(verified["data"], state)
        check_evidence(verified["data"], matches, editions, state)
        warm = get(url + "/v2/verified?" + query, "verified-warm")
        assert warm["data"] == verified["data"]
        plans_url = base + "/packages/fax-opening/adoptions?"
        # No missing future Draw may become authorized simply by migrating.
        # The real Gen II endpoint must fail closed even for this genuine HEAD.
        request(plans_url + urlencode({"expected_revision_id": HEAD}), 409)
        request(plans_url + urlencode({"expected_revision_id": "foreign-head"}), 409)
        print("GEN2_OUTSIDE_APPROVED_DRAW_REJECTED", HEAD, flush=True)
    # This is a separate server process, not a warm HTTP cache.
    with serve(target, RUN, BRANCH) as base:
        reopened = get(base + "/calendar-tour", "legacy-full-cold-gen2")
        assert reopened["saved_head_revision_id"] == HEAD
        check_position(reopened, state)
        check_evidence(reopened, matches, editions, state)
        for key in ("edition_evidence", "contributions"):
            assert reopened[key] == verified["data"][key]
    print("GEN2_REOPEN_VERIFIED", HEAD, flush=True)


def retain_migration_root(target, destination, *, run=RUN, branch=BRANCH, head=HEAD):
    # Preserve the successful production migration before extra parity assertions.
    # The diagnostic conclusion, not this filename, determines full parity.
    assert not destination.exists()
    with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as src:
        with closing(sqlite3.connect(destination)) as dst:
            src.backup(dst)
            assert dst.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
            assert dst.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
    from beta_engine.experiment_gen2.l5store import L5Store
    with closing(L5Store(destination, run_id=run)) as store:
        rid, _ = store.branch_head(run, branch)
        assert rid == head
    print("GEN2_RETAINED_ROOT", digest(destination), destination.stat().st_size, flush=True)


def main(root):
    (source,) = root.glob("test_native_*0/pair.db")
    source = source.resolve(strict=True)
    before = digest(source)
    target = root / "gen2-w4.db"
    try:
        config = json.loads((source.parent / "fax-test-points-v1.json").read_text())
        tables = {r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]}
        content = read_source(source)
        state, matches, editions = verify_reference(content, tables)
        start = time.monotonic()
        result = migrate(
            source, target, run_id=RUN, branch_id=BRANCH, expected_head=HEAD,
        )
        print("GEN2_MIGRATED", round(time.monotonic() - start, 3), json.dumps(result), flush=True)
        retain_migration_root(target, root / "gen2-migration-root.db")
        verify_ledger(target, content, state)
        verify_http(target, state, matches, editions)
        print("GEN2_W4_PASS", HEAD, "no new commands or pre-migration replay", flush=True)
    finally:
        assert digest(source) == before
        print("SOURCE_BYTES_UNCHANGED", before, flush=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("The diagnostic requires enabled assertions")
    main(Path(sys.argv[1]).resolve())
