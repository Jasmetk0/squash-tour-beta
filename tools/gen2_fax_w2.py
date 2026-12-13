"""Exercise the distinct W2 Saved FAX histories on private SQLite copies in real processes."""

import argparse
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2.internal import migrate
from beta_engine.infrastructure.db.saved_v2_store import read_payload

EDITION = "FAX-ACCEPT-WT-004"
HEADS = {
    "v4": ("saved-revision-8efa3068db2f43d68b706e88845eef6f",
           "4975ef29dcb91451b0fc68073b58d0ec2aa2a6acba5d8d4a379c1f3d74f489be",
           "5d9aa47aab2ce41c944b8b70b652aa418000db45507e003d357d988b39707163"),
    "v5": ("saved-revision-c8f3b91f9cb349dabdc28d3f1a8b0a89",
           "ac3415033d0aeb66e4f36341bafceeb640eca06f9c0b3cac5635cf8d88f513eb",
           "82d368301ead4cb2e4403ba5bbf37088db6cc61dbcfe97352569b15b073a72d3"),
}


def sha(database):
    with database.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def source_identity(source, version):
    head, fingerprint, receipt_hash = HEADS[version]
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row, = db.execute(
            "SELECT r.run_id, r.branch_id, r.payload_json FROM run_branches b "
            "JOIN branch_saved_revisions r ON r.revision_id=b.saved_head_revision_id "
            "AND r.run_id=b.run_id AND r.branch_id=b.branch_id WHERE r.revision_id=?", (head,),
        )
        run, branch, raw = row
        tour = json.loads(read_payload(db, run, raw))["content"]["calendar_tour_authority"]
    assert tour["fingerprint"] == fingerprint
    receipt = tour["state"]["receipts"][0]
    assert canonical_hash(receipt) == receipt_hash
    return run, branch, head, receipt


def request(url, expected, body=None, *, timeout=120):
    req = Request(url, data=json.dumps(body).encode() if body is not None else None,
                  headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=timeout) as response:
            status, data = response.status, response.read()
    except HTTPError as exc:
        status, data = exc.code, exc.read()
    assert status == expected, (url, status, data[:650])
    return json.loads(data)


@contextmanager
def serve(database, run, branch):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [sys.executable, "-m", "beta_engine.experiment_gen2.internal", "serve",
               str(database), "--run", run, "--branch", branch, "--port", str(port)]
    child = subprocess.Popen(command)
    base = f"http://127.0.0.1:{port}"
    try:
        until = time.monotonic() + 120
        while child.poll() is None and time.monotonic() < until:
            try:
                assert request(base + "/health", 200)["engine"] == "gen2"
            except URLError:
                time.sleep(0.25)
                continue
            yield base + f"/admin/runs/{run}/branches/{branch}"
            return
        raise RuntimeError("Internal Gen II Admin startup failed")
    finally:
        child.terminate()
        try:
            child.wait(timeout=15)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def command(view, plan):
    return {"action": "adopt-saved-draw", "data": plan, "command_id": "w2-review-004",
            "expected_saved_head": view["saved_head_revision_id"], "seed": 231,
            "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": view["tour_fingerprint"], "operator_label": "Admin",
            "audit_reason": "Authenticate the original Saved W2 feeder on an isolated copy"}


def pending_entry(url, view, plans):
    pending = view["pending_opening_entry"]
    assert "opening_entry_required:W2" in view["transition_blockers"]
    due = pending["operations"]
    assert due["qualification"] == ["FAX-ACCEPT-WT-009", "FAX-ACCEPT-WT-010"]
    assert due["main_close"] == ["FAX-ACCEPT-WT-011"] and due["main_open"] == ["FAX-ACCEPT-WT-012"]
    first = "cd847694356380acae6be83391331f512efd0fbdcfdf70e230194b1c72cc79f3"
    assert pending["qualification_rankings"] == {eid: first for eid in due["qualification"]}
    assert pending["main_closing_ranking"] == "b3ff69369db9b2a381e3989b3aeaddc5f169ceb9a874e68f15afd2f484f5802c"
    assert pending["requires_live_decisions"]
    request(plans, 409)
    for action in ("adopt-saved-draw", "transition", "next-slot"):
        data = {"event_id": EDITION} if action == "adopt-saved-draw" else {}
        response = request(url + "/preview", 409, dict(command(view, data), action=action))
        assert "W2" in str(response), response
    assert request(url, 200) == view
    print("W2_PENDING", json.dumps(pending), flush=True)
    return pending


def adopt(url, view, plans):
    plan, = request(plans, 200)
    assert plan["event_id"] == EDITION
    cmd = command(view, plan)
    request(url + "/preview", 409, dict(cmd, data=dict(plan, source_plan_fingerprint="0" * 64)))
    preview = request(url + "/preview", 200, cmd)
    submission = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
    request(url + "/execute", 409, dict(submission, expected_preview_fingerprint="0" * 64))
    assert request(url, 200) == view
    result = request(url + "/execute", 201, submission)
    assert result["adopted_source_plan_fingerprint"] == plan["source_plan_fingerprint"]
    assert request(url + "/execute", 201, submission) == result
    live = request(url, 200)
    assert not live["saved"] and live["saved_head_revision_id"] == view["saved_head_revision_id"]
    request(plans, 409)
    receipt = request(url + "/save", 201, {
        "expected_draft_version": live["draft_version"],
        "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
    })
    request(plans, 409)
    return receipt["saved_revision"]["revision_id"]


def week_two(url, view, plans):
    from beta_engine.application.native_entry_validation import NativeEntryResolution

    ctx = pending_entry(url, view, plans)
    cmd = dict(command(view, {"scope": "fax-second-week.v1"}), action="resolve-live-entry",
               command_id="resolve-simultaneous-week-two",
               audit_reason="Resolve the approved W2 v5 slot on the original Saved sources")
    wrong = dict(cmd, data=dict(cmd["data"], players=[]))
    request(url + "/preview", 409, wrong)
    preview = request(url + "/preview", 200, cmd)
    assert preview == request(url + "/preview", 200, cmd)
    assert request(url, 200) == view
    submission = {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
                  "explicit_confirmation": True}
    request(url + "/execute", 409, dict(submission, expected_preview_fingerprint="0" * 64))
    assert request(url, 200) == view
    result = request(url + "/execute", 201, submission)
    assert result == request(url + "/execute", 201, submission) == preview["impact"]
    entry = result["entry"]
    assert entry["main_closed"]["ranking"] == ctx["main_closing_ranking"]
    assert entry["main_closed"]["count"] == 428
    assert [a["event_id"] for a in entry["announcements"]] == ctx["operations"]["announcement"]
    validation = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    batch = validation.to_validated_entry_slot().to_submission_batch()
    assert batch.fingerprint == entry["submission_batch_fingerprint"]
    assert set(entry["fields"]) == set(ctx["qualification_rankings"])
    occupied = set()
    for eid, row in entry["fields"].items():
        assert row["ranking"] == ctx["qualification_rankings"][eid]
        field = row["field"]
        entrants = [*field["direct_main_player_ids"], *field["qualification_player_ids"],
                    *row["wild_cards"]["original_wild_card_player_ids"]]
        assert len(entrants) == len(set(entrants)) == (36 if eid.endswith("009") else 52)
        assert not occupied.intersection(entrants)
        occupied.update(entrants)
    live = request(url, 200)
    assert not live["saved"] and live["saved_head_revision_id"] == view["saved_head_revision_id"]
    request(plans, 409)
    saved = request(url + "/save", 201, {
        "expected_draft_version": live["draft_version"],
        "expected_calendar_tour_fingerprint": live["tour_fingerprint"],
    })
    summary = {"fields": {eid: (field["main"], field["qualification"])
                          for eid, field in entry["fields"].items()},
               "main_close": entry["main_closed"], "main_opened": entry["main_count"],
               "announced": [a["event_id"] for a in entry["announcements"]],
               "applications": len(batch.submissions), "players": len(occupied),
               "entry_hash": canonical_hash(entry)}
    print("W2_SLOT", json.dumps(summary), flush=True)
    assert summary["entry_hash"] == "d13906bd5c48087fda99bc323dd7fd23c7e0c76828f0eb15c358525698fe66f1"
    return saved["saved_revision"]["revision_id"], summary, submission, result


def apply_action(url, view, action, name, edition=None):
    cmd = dict(command(view, {}), action=action, command_id=name, edition_id=edition,
               audit_reason="Continue v5 W2 from its confirmed simultaneous slot")
    preview = request(url + "/preview", 200, cmd)
    response = request(url + "/execute?include_inspection=true", 201, {
        "command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
        "explicit_confirmation": True,
    })
    updated = response["inspection"]
    assert not updated["saved"] and updated["saved_head_revision_id"] == view["saved_head_revision_id"]
    return updated, response["result"]


def publish(url, view):
    receipt = request(url + "/save", 201, {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    })
    result = request(url, 200)
    assert result["saved"] and result["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
    return result


def play_three(base, view):
    url = base + "/calendar-tour"
    plans = base + "/packages/fax-opening/adoptions?expected_revision_id=" + view["saved_head_revision_id"]
    adopted = adopt(url, view, plans)
    view = request(url, 200)
    assert view["saved_head_revision_id"] == adopted
    current = "FAX-ACCEPT-WT-003"
    ids = set()
    slots = 0
    while view["next_slot"]:
        assert slots < 10
        assert {m["edition_id"] for m in view["next_slot"]["matches"]} == {current}
        slots += 1
        view, result = apply_action(url, view, "next-slot", f"v5-w2-slot-{slots}")
        matches = result["impact"]["selected_match_ids"]
        assert matches and not ids.intersection(matches)
        ids.update(matches)
    assert len(ids) == 35, (len(ids), slots)
    view = publish(url, view)
    authority, = [a for a in view["state"]["editions"] if a["edition"]["edition_id"] == current]
    assert authority["tournament_fingerprint"] and not authority["result_confirmed"]
    view, _ = apply_action(url, view, "confirm-result", "v5-confirm-003", current)
    view = publish(url, view)
    assert not view["transition_blockers"], view["transition_blockers"]
    view, _ = apply_action(url, view, "transition", "v5-transition-w2")
    view = publish(url, view)
    assert view["state"]["week"]["week"] == 3
    assert {"saved_draw_required:FAX-ACCEPT-WT-005", "saved_draw_required:FAX-ACCEPT-WT-006"} <= set(view["transition_blockers"])
    result = {"matches": len(ids), "slots": slots, "draw_004": adopted,
              "result_003": authority["tournament_fingerprint"],
              "checkpoint": view["checkpoint_fingerprint"],
              "tour": view["tour_fingerprint"], "players": canonical_hash(view["players"]),
              "ranking": canonical_hash(view["state"]["rankings"][-1]),
              "w3_blockers": view["transition_blockers"]}
    print("W3_REACHED", json.dumps(result), flush=True)
    assert result["result_003"] == "7fe6821c756c7e254e87bac80ae5cf33a4b9a21f8d1673065dc4468b621e3996"
    return view["saved_head_revision_id"], result


def check_week_three(base, view):
    """A real W3 boundary. No inferred applications, no prematurely playable slots."""
    pending = view["pending_opening_entry"]
    assert pending["requires_live_decisions"] and pending["supported"]
    due = pending["operations"]
    assert due["qualification"] == ["FAX-ACCEPT-WT-011"]
    assert due["main_close"] == ["FAX-ACCEPT-WT-012"]
    assert due["main_open"] == ["FAX-ACCEPT-WT-013", "FAX-ACCEPT-WT-014"]
    assert due["draw"] == ["FAX-ACCEPT-WT-005", "FAX-ACCEPT-WT-006"]
    assert "opening_entry_required:W3" in view["transition_blockers"]
    url = base + "/calendar-tour"
    plans = base + "/packages/fax-opening/adoptions?expected_revision_id=" + view["saved_head_revision_id"]
    request(plans, 409)
    for action in ("adopt-saved-draw", "transition", "next-slot", "resolve-live-entry"):
        cmd = dict(command(view, {}), action=action, command_id="blocked-w3-" + action)
        response = request(url + "/preview", 409, cmd)
        assert "W3" in str(response) or action == "resolve-live-entry" and "clean Saved" in str(response), response
    assert request(url, 200) == view
    return pending


def verify(source, version):
    run, branch, head, first = source_identity(source, version)
    database = Path("fax-verification/migrated.db")
    print("W2_SOURCE", version, head, flush=True)
    evidence = migrate(source, database, run_id=run, branch_id=branch, expected_head=head,
                       saved_draw_events=(("2000/2001", EDITION),) if version == "v4" else ())
    if version == "v5":
        # Save an isolated, authenticated migration for the independent fixed-input trial.
        import shutil

        journal = Path(str(database) + "-wal")
        assert not journal.exists() or journal.stat().st_size == 0
        target = database.with_name("before-http.db")
        assert not target.exists()
        shutil.copyfile(database, target)
        assert sha(target) == sha(database)
    result = {"migration": evidence, "history": version}
    print("W2_MIGRATED", json.dumps(result), flush=True)
    with serve(database, run, branch) as base:
        url = base + "/calendar-tour"
        view = request(url, 200)
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert request(url + "/execute", 201, first["request"]) == first["result"]
        plans = base + "/packages/fax-opening/adoptions?expected_revision_id=" + head
        if version == "v4":
            assert "pending_opening_entry" not in view
            head = adopt(url, view, plans)
        else:
            head, result["slot"], submission, outcome = week_two(url, view, plans)
    with serve(database, run, branch) as base:
        view = request(base + "/calendar-tour", 200)
        assert view["saved"] and view["saved_head_revision_id"] == head
        if version == "v5":
            assert "pending_opening_entry" not in view
            assert "opening_entry_required:W2" not in view["transition_blockers"]
            assert request(base + "/calendar-tour/execute", 201, submission) == outcome
            new = dict(submission["command"], command_id="repeat-w2",
                       expected_saved_head=head, expected_tour_fingerprint=view["tour_fingerprint"])
            request(base + "/calendar-tour/preview", 409, new)
            head, result["play"] = play_three(base, view)
        else:
            assert "saved_draw_required:" + EDITION not in view["transition_blockers"]
    if version == "v5":
        with serve(database, run, branch) as base:
            view = request(base + "/calendar-tour", 200)
            assert view["saved"] and view["saved_head_revision_id"] == head
            assert view["checkpoint_fingerprint"] == result["play"]["checkpoint"]
            assert view["tour_fingerprint"] == result["play"]["tour"]
            assert canonical_hash(view["players"]) == result["play"]["players"]
            assert canonical_hash(view["state"]["rankings"][-1]) == result["play"]["ranking"]
            result["next"] = check_week_three(base, view)
            assert request(base + "/calendar-tour/execute", 201, submission) == outcome
    from beta_engine.experiment_gen2.l5audit import replay_audit
    from beta_engine.experiment_gen2.l5store import L5Store
    with closing(L5Store(database, run_id=run)) as store:
        report = replay_audit(store, run, branch, from_anchor=False)
        expected = 1 if version == "v4" else result["play"]["slots"] + 4
        assert report["head"] == head and report["steps"] == expected
        assert store.db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)
        assert store.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    result["replay"] = report
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=("v4", "v5"))
    args = parser.parse_args()
    source = Path("fax-verification/seed.db")
    digest = sha(source)
    report = verify(source, args.version)
    assert sha(source) == digest
    report["input"] = digest
    with Path("fax-verification/verified.json").open("x", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
    print("W2_VERIFIED", json.dumps(report), flush=True)
