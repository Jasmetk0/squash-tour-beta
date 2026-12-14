"""Play and authenticate one real opening week of the separately bootstrapped Finals copy."""

import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3

from beta_engine.application.fax_opening_history import CALENDAR
from beta_engine.application.pre_alpha_fax_reference_finals import FINALS_ID, FINALS_KEY
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tests.api.test_fax_native_eleven_notice import _inspect, _joint, _reopen, _verify_joint, _verify_w2
from tests.api.test_fax_native_following import EVENTS, _play_week
from tests.api.test_fax_native_opening import _digest, _http, _restart, _save, _tour
from tests.api.test_fax_opening_competition import _validate
from tests.support.fax_reference import copy_reference_source, compute_source_tree_hash, FAX_REFERENCE_V1_SOURCE_TREE_HASH
from tools.gen2_fax_w2 import sha, source_identity
from tools.phase4_fax_bootstrap import ORIGINAL, PROPOSED, inspect_calendar, log


def receipt(root, stage):
    return json.loads((root / f"{stage}.json").read_text())


def scope_of(root):
    copy = receipt(root, "population")
    return {key: copy[key] for key in ("run_id", "branch_id")}


def saved(repo, scope, head):
    branch = repo.get_branch_revision_state(branch_id=scope["branch_id"])
    assert branch.saved_head_revision_id == head and branch.working_draft.status == "clean"
    assert repo.verify_branch_saved_revision_hash(revision_id=head)
    return branch.saved_revision


def stage(server, scope, name, head, expected=200):
    url = _tour(server, scope).removesuffix("/calendar-tour") + "/packages/fax-opening/"
    return _http(url + name, {"expected_revision_id": head, "explicit_confirmation": True}, expected)


def validation_slots(applications):
    counts = Counter()
    # Same reviewed YW30–36 history as the original eleven-notice fixture.
    dates = (-7, -7, -6, -5, -4, -4, -3, -2, -1, -1)
    for key, count in applications.items():
        event, kind = key.split(":")
        n = int(event[-3:])
        assert 1 <= n <= len(dates) and event == f"FAX-ACCEPT-WT-{n:03}"
        assert kind in ("main", "qualification")
        offset = dates[n - 1] + (2 if kind == "qualification" else 0)
        counts[offset] += count
    assert sorted(counts) == list(range(-7, 0))
    return counts


def validate(root):
    scope = scope_of(root)
    history = receipt(root, "history")
    head = history["saved_revision_id"]
    assert head == receipt(root, "reopened_history")["verified_saved"]
    assert not (root / "pair.db").exists()
    uri = (root / "fresh.db").resolve(strict=True).as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as src, closing(sqlite3.connect(root / "pair.db")) as dst:
        src.backup(dst)
        assert dst.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    with _restart(root) as server:
        repo = server.app.state.runtime.repository
        saved(repo, scope, head)
        before = _digest(root)
        stage(server, scope, "draw", head, 409)
        assert _digest(root) == before
        counts = validation_slots(history["applications"])
        heads = []
        for offset, count in sorted(counts.items()):
            _validate(server.base_url, scope, offset, head, count)
            latest = repo.get_branch_revision_state(branch_id=scope["branch_id"]).saved_head_revision_id
            assert latest != head
            saved(repo, scope, latest)
            head = latest
            heads.append(head)
            print("VALIDATED", offset, count, head, flush=True)
        assert sum(counts.values()) == history["application_count"] and len(set(heads)) == 7
        log(root, "validated", {"counts": counts, "saved": heads, "total": sum(counts.values())})


def draw(root):
    scope = scope_of(root)
    head = receipt(root, "validated")["saved"][-1]
    with _restart(root) as server:
        repo = server.app.state.runtime.repository
        saved(repo, scope, head)
        result = stage(server, scope, "draw", head)
        draw_id = result["saved_revision_id"]
        saved(repo, scope, draw_id)
        health = stage(server, scope, "health", draw_id)
        health_id = health["saved_revision_id"]
        saved(repo, scope, health_id)
        assert len({head, draw_id, health_id}) == 3
        log(root, "draw_and_health", {"draw": draw_id, "health": health_id,
                                     "health_fingerprint": health["health_fingerprint"]})


def native(root):
    scope = scope_of(root)
    head = receipt(root, "draw_and_health")["health"]
    with _restart(root) as server:
        repo = server.app.state.runtime.repository
        saved(repo, scope, head)
        draft = stage(server, scope, "native", head)
        opened = _save(_tour(server, scope), draft)
        proof = _inspect(server, scope, opened, root)
        saved(repo, scope, opened)
        log(root, "w1", {"head": opened, "proof": proof})


def joint(root):
    scope = scope_of(root)
    w1 = receipt(root, "w1")
    _reopen(root, scope, w1["head"], w1["proof"])
    with _restart(root) as server:
        head, digest = _joint(server, scope, w1["head"], execute=True)
        log(root, "entry", {"head": head, "digest": digest})


def play(root):
    scope = scope_of(root)
    entry = receipt(root, "entry")
    _verify_joint(root, scope, entry["head"], entry["digest"])
    with _restart(root) as server:
        url = _tour(server, scope)
        head = _play_week(url, _http(url), 1, EVENTS[:2], expected=EVENTS[1:3])
        saved(server.app.state.runtime.repository, scope, head)
        log(root, "w2", {"head": head, "entry": entry["digest"]})


def summarize(db_root, scope, head, *, planned):
    with _restart(db_root) as server:
        revision = saved(server.app.state.runtime.repository, scope, head)
        packages = load_saved_run_package_state(revision.payload, **scope)
        calendar, = [v for v in packages.package_versions if v.package_id == CALENDAR]
        clock = RunCalendar.from_metadata(revision.payload["run"]["run_calendar"])
        if planned:
            assert calendar.source_fingerprint == PROPOSED
            assert inspect_calendar(packages, clock) == receipt(db_root, "reopened_history")["schedule"]
        else:
            assert calendar.source_fingerprint == ORIGINAL and FINALS_KEY not in calendar.provenance
            last, = [e for e in packages.entities if e.source_package_id == CALENDAR
                     and e.source_entity_id == "FAX-ACCEPT-WT-080"]
            assert last.payload["category"] == "PLATINUM" and last.payload["qualification_draw_size"] == 24
        state = revision.payload["content"]["calendar_tour_authority"]["state"]
        assert state["week"]["week"] == 2
        completed = {eid: item for r in state["receipts"]
                     for eid, item in r["result"].get("completed_editions", {}).items()}
        assert sorted(completed) == list(EVENTS[:2])
        matches = {eid: len(r["match_ids"]) for eid, r in completed.items()}
        awards = [row for item in completed.values() for row in item["prepared_awards"]]
        assert [matches[eid] for eid in EVENTS[:2]] == [35, 51]
        assert len(awards) == 88
        for ordinal in (0, 1):
            public = _http(server.base_url + f"/viewer/runs/{scope['run_id']}/calendar-tour?week_ordinal={ordinal}")
            assert FINALS_ID not in json.dumps(public)
        return {
            "head": head, "calendar": calendar.source_fingerprint, "planned_finals": planned,
            "confirmed_matches": matches, "awards": len(awards),
            "points": sum(a["ranking_points_awarded"] for a in awards),
            "official_w2": canonical_hash(state["rankings"][-1]),
            "tour": canonical_hash(state), "opening_race_results": state["opening_finals_race"]["eligible_result_count"],
            "week": 2, "season_completed": False,
        }


def verify(root):
    scope = scope_of(root)
    w2 = receipt(root, "w2")
    _verify_w2(root, scope, w2["head"], w2["entry"], receipt(root, "points"))
    log(root, "new_checked", summarize(root, scope, w2["head"], planned=True))


def original(root):
    source = root.parent / "source.db"
    digest = sha(source)
    assert digest == "da7f46973544fa257e1fcbc4b4fa5207c1669ddcccce30053cae6bc225e6ba1c"
    run, branch, head, first = source_identity(source, "v5")
    scope = dict(run_id=run, branch_id=branch)
    work = root.parent / "original-copy"
    work.mkdir(mode=0o700)
    copy_reference_source(repository_root=Path.cwd(), destination=work / "world-packages/official_fax_world")
    shutil.copyfile(root / "fax-test-points-v1.json", work / "fax-test-points-v1.json")
    shutil.copyfile(source, work / "pair.db")
    assert _digest(work).hex() == digest
    _verify_w2(work, scope, head, canonical_hash(first), receipt(root, "points"))
    result = summarize(work, scope, head, planned=False)
    assert sha(source) == digest
    log(root, "original_checked", dict(result, source=digest))


if __name__ == "__main__":
    stages = {"validate": validate, "draw": draw, "native": native, "joint": joint,
              "play": play, "verify": verify, "original": original}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=stages)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    work = args.root.resolve()
    stages[args.stage](work)
    assert compute_source_tree_hash(work / "world-packages/official_fax_world") == FAX_REFERENCE_V1_SOURCE_TREE_HASH
