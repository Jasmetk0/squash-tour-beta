"""Adversarial restart-report guards. Synthetic documents are not runtime proof."""
from contextlib import closing
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess

import pytest

from beta_engine.domain.run_revisions import saved_revision_content_hash
from tools.release_calendar_cup import check_cup_source, check_restart_cup
from tools.release_calendar_evidence import CalendarEvidence
from tools.release_calendar_retention import record_retention
from tools.release_calendar_restart import (
    discover_database, validate_restart_report,
)
from tools.release_calendar_world import check_pinned_world

SHA = "a" * 40
RID, ACTIVE = "run", "branch-alt"
CONFIG = {"schema_version": "run_calendar.v1", "weeks_per_year": 80,
          "season_start_year_week": 80, "start_year": 2100, "season_count": 2}


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()


def hashed(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def put(root, path, value):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encoded(value))
    return {"path": path, "sha256": hashlib.sha256(target.read_bytes()).hexdigest()}


def load(root, ref):
    return json.loads((root / ref["path"]).read_text())


def persist(root, report):
    put(root, "result.json", report)
    return root / "result.json"


def artifact(root, path, data):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return {"path": path, "sha256": hashlib.sha256(data).hexdigest()}


def fixture_clock(kind):
    return {**CONFIG, "season_start_year_week": 80 if kind == "worker" else 79}


def fixture_identities():
    return {"run_id": RID, "active_branch_id": ACTIVE,
            "branches": [{"branch_id": "branch", "saved_head_revision_id": "original-head"},
                         {"branch_id": ACTIVE, "saved_head_revision_id": "active-head"}],
            "tasks": [], "saved_revision_hashes": {}}


def fixture_task_specifications(kind):
    if kind == "worker":
        return [("native-full", "target_reached", 2, 1, 1)]
    return [("open-last-week", "target_reached", 1, 0, 80),
            ("finish-original-run", "complete", 1, 0, 80),
            ("explicit-new-continuation", "target_reached", 2, 1, 1)]


def seed_fixture_tasks(db, clock, identities, kind):
    task_views = []
    for index, (name, state, horizon, season, week) in enumerate(fixture_task_specifications(kind)):
        task_id = f"task-{index}"
        source = "extended-source" if name == "explicit-new-continuation" else "source-before"
        command = {"command_id": name, "run_id": RID, "branch_id": ACTIVE,
                   "execution_calendar": {**clock, "season_count": horizon},
                   "target_week": None if name == "finish-original-run" else {"season_index": season, "week": week},
                   "expected_revision_id": source, "seed": 231}
        payload = json.dumps({"command": command, "state": state})
        db.execute("INSERT INTO full_simulation_tasks VALUES (?,?,?,?,?)",
                   (RID, task_id, ACTIVE, name, payload))
        identities["tasks"].append({"task_id": task_id, "branch_id": ACTIVE,
            "parent_command_id": name, "original_command": command, "state": state,
            "payload_sha256": hashlib.sha256(payload.encode()).hexdigest()})
        task_views.append({"task_id": task_id, "run_id": RID, "branch_id": ACTIVE,
                           "parent_command_id": name, "error": None, "calendar_revision_id": source,
                           "state": state, "original_command": command,
                           "execution_calendar": {**clock, "season_count": horizon},
                           "current_week": {"season_index": season, "week": week},
                           "progress_evidence": {"kind": "terminal_frozen"},
                           "lease_expires_at_unix": None, "needs_operator_action": False})
    return task_views


def seed_fixture_database(database, clock, identities, kind):
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE runs (run_id TEXT, metadata_json TEXT)")
        db.execute("CREATE TABLE run_branches (run_id TEXT, branch_id TEXT, saved_head_revision_id TEXT, forked_from_branch_id TEXT)")
        db.execute("CREATE TABLE full_simulation_tasks (run_id TEXT, task_id TEXT, branch_id TEXT, parent_command_id TEXT, payload_json TEXT)")
        db.execute("CREATE TABLE branch_saved_revisions (run_id TEXT, revision_id TEXT PRIMARY KEY, "
                   "content_hash TEXT, branch_id TEXT, sequence INTEGER, parent_revision_id TEXT, "
                   "kind TEXT, payload_schema_version TEXT, change_summary_json TEXT, created_at TEXT, "
                   "content_hash_algorithm TEXT)")
        db.execute("INSERT INTO runs VALUES (?,?)", (RID, json.dumps({"run_calendar": clock})))
        for branch in identities["branches"]:
            bid = branch["branch_id"]
            db.execute("INSERT INTO run_branches VALUES (?,?,?,?)",
                       (RID, bid, branch["saved_head_revision_id"], "branch" if bid == ACTIVE else None))
        return seed_fixture_tasks(db, clock, identities, kind)


def sporting_hash(value):
    canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def fixture_knockout(kind):
    edition = "worker-cup" if kind == "worker" else "terminal-cup"
    week = {"season_index": 0, "week": 79 if kind == "worker" else 80}
    matches = []
    for label, winner, loser in (("sf1", "3", "0"), ("sf2", "2", "1"), ("final", "3", "2")):
        name = f"{edition}:{label}"
        a, b = (winner, loser) if label == "final" else (loser, winner)
        matches.append({"run_id": RID, "branch_id": ACTIVE, "week": dict(week), "match_id": name, "result": {
            "match_id": name, "player_a_id": a, "player_b_id": b,
            "winner_player_id": winner, "loser_player_id": loser,
        }})
    event = {"run_id": RID, "branch_id": ACTIVE, "scope": "configured_tour_knockout", "week": week,
             "tournament_id": edition, "entrant_ids": ["0", "3", "1", "2"], "matches": matches,
             "prepared_policy": {"champion": 100, "finalist": 60, "semifinal": 30, "validity_weeks": 80},
            "prepared_awards": [
                {"player_id": "2", "reached_stage": "finalist", "main_points": 60},
                {"player_id": "1", "reached_stage": "semifinal", "main_points": 30},
                {"player_id": "0", "reached_stage": "semifinal", "main_points": 30},
                {"player_id": "3", "reached_stage": "champion", "main_points": 100},
            ]}
    source = sporting_hash({k: v for k, v in event.items() if k != "prepared_awards"})
    for award in event["prepared_awards"]:
        award["source_tournament_fingerprint"] = source
        award["source_policy_fingerprint"] = sporting_hash(event["prepared_policy"])
    return event


def _boundary(kind):
    return "finish-original-run" if kind == "extension" else "move-to-next-season"


def _closure():
    return {"run_id": RID, "branch_id": ACTIVE, "completed_week": {"season_index": 0, "week": 80},
            "parent_command_id": "finish-original-run", "fingerprint": "b" * 64,
            "closing_ranking": {"rows": [{"player_id": "3", "points": 100}]}}


def fixture_tour(kind):
    event = fixture_knockout(kind)
    return {"run_id": RID, "branch_id": ACTIVE, "week": {"season_index": 1, "week": 1},
            "transitions": [{"command_id": "move-to-next-season",
                             "completed_week": {"season_index": 0, "week": 80},
                             "target_week": {"season_index": 1, "week": 1},
                             "public_event": {"kind": "season_transition_completed"}}],
            "editions": [{"edition": {"edition_id": event["tournament_id"]}, "result_confirmed": True,
                          "tournament_fingerprint": sporting_hash(event)}]}


def fixture_saved_revision(revision, bid, clock, kind):
    active_parent = "extended-source" if kind == "extension" else "source-before"
    active_sequence = 4 if kind == "extension" else 3
    lineage = {"initial": (1, None, "branch"), "original-head": (2, "initial", "branch"),
               "source-before": (2, "initial", ACTIVE), "extended-source": (3, "source-before", ACTIVE),
               "active-head": (active_sequence, active_parent, ACTIVE)}
    sequence, parent, origin = lineage[revision]
    old_clock = {**clock, "season_count": 2 if kind == "worker" else 1}
    fields = {"revision_id": revision, "run_id": RID, "branch_id": origin,
              "sequence": sequence, "parent_revision_id": parent, "kind": "manual_save",
              "payload_schema_version": "fixture_saved.v1", "change_summary": {},
              "payload": {"run": {"run_calendar": old_clock if revision in {"initial", "source-before"} else clock},
                          "content": {"fixture": "guard-only"}}}
    if revision == "active-head":
        if kind == "extension":
            fields["payload"]["run"]["native_branch_closures"] = {ACTIVE: _closure()}
        fields["payload"]["content"]["native_fork_runtime"] = {
            "state": {"tour": fixture_tour(kind), "tournaments": [fixture_knockout(kind)]},
        }
    content_hash = saved_revision_content_hash(**fields)
    return {**fields, "branch_id": bid, "revision_branch_id": origin, "content_hash": content_hash,
            "created_at": "2026-12-12 09:00:00"}


def _history_entry(detail):
    return {k: v for k, v in detail.items() if k not in {"payload", "branch_id", "run_id"}}


def fixture_branch_history(branch, clock, kind):
    bid, head = branch["branch_id"], branch["saved_head_revision_id"]
    history_path = f"/run-containers/run/branches/{bid}/saved-revisions"
    revisions = ["initial", head] if bid != ACTIVE else ["initial", "source-before", "active-head"]
    if kind == "extension" and bid == ACTIVE:
        revisions.insert(2, "extended-source")
    state = {"history:" + bid: {"run_id": RID, "branch_id": bid, "saved_head_revision_id": head,
             "next_before_sequence": None, "has_more_older": False,
             "total_count": len(revisions), "saved_revisions": [{"revision_id": r} for r in revisions]}}
    routes = {"history:" + bid: history_path + "?limit=200"}
    hashes = {}
    for revision in sorted(revisions):
        role = f"revision:{bid}:{revision}"
        routes[role] = history_path + "/" + revision
        state[role] = fixture_saved_revision(revision, bid, clock, kind)
        state[role].update(is_branch_head=revision == head, content_hash_algorithm="sha256",
                           is_shared_revision=bid != state[role]["revision_branch_id"])
        hashes[revision] = state[role]["content_hash"]
    for item in state["history:" + bid]["saved_revisions"]:
        detail = state[f"revision:{bid}:{item['revision_id']}"]
        item.update(_history_entry(detail))
    return state, routes, hashes


def fixture_branch_tour(branch, clock, task_views):
    bid, head = branch["branch_id"], branch["saved_head_revision_id"]
    route = f"/admin/runs/run/branches/{bid}"
    state = {"tour:" + bid: {"run_id": RID, "branch_id": bid, "saved_head_revision_id": head,
             "saved": True, "run_calendar": clock,
             "state": {"week": {"season_index": 1 if bid == ACTIVE else 0, "week": 1 if bid == ACTIVE else 2}},
             "saved_completed_seasons": [0] if bid == ACTIVE else [],
             "players": [{"player_id": str(i)} for i in range(4)]},
             "tasks:" + bid: {"tasks": task_views if bid == ACTIVE else []}}
    if bid == ACTIVE:
        state["tour:" + bid]["state"] = fixture_tour("worker" if clock["season_start_year_week"] == 80 else "extension")
    routes = {"tour:" + bid: route + "/calendar-tour",
              "tasks:" + bid: route + "/authoritative-simulation/full-simulation/tasks"}
    return state, routes


def fixture_signed_season(kind):
    extra = {"next_season_index": 1}
    if kind == "extension":
        extra = {"next_season_index": None, "closure_marker_fingerprint": _closure()["fingerprint"],
                 "closing_ranking": _closure()["closing_ranking"]}
    return {"run_id": RID, "branch_id": ACTIVE, "saved_head_revision_id": "active-head",
            "selected": {**extra, "season_label": "2100/2101",
                         "run_id": RID, "branch_id": ACTIVE, "boundary_command_id": _boundary(kind),
                         "source_tour_fingerprint": sporting_hash(fixture_tour(kind)),
                         "season_index": 0, "weeks_per_season": 80, "completed_edition_count": 1,
                         "editions": [{"edition_id": "worker-cup" if kind == "worker" else "terminal-cup",
                                       "week": 79 if kind == "worker" else 80,
                                       "source_tournament_fingerprint": sporting_hash(fixture_knockout(kind)),
                                       "champion_player_id": "3", "finalist_player_id": "2"}],
                         "players": [{"awarded_points": n, "player_id": str(i),
                                      "edition_appearances": 1, "titles": int(i == 3), "finals": int(i == 2)}
                                     for i, n in enumerate((30, 30, 60, 100))]}}


def fixture_snapshot(identities, clock, task_views, kind):
    state = {"run": {"run_id": RID, "metadata_json": {"run_calendar": clock}},
             "branches": {"run_branches": [{"run_id": RID, **b} for b in identities["branches"]]}}
    routes = {"run": "/run-containers/run", "branches": "/run-branches?run_id=run"}
    for branch in identities["branches"]:
        tour, tour_routes = fixture_branch_tour(branch, clock, task_views)
        history, history_routes, hashes = fixture_branch_history(branch, clock, kind)
        state.update(tour)
        state.update(history)
        routes.update(tour_routes)
        routes.update(history_routes)
        identities["saved_revision_hashes"].update(hashes)
    source = sporting_hash(fixture_tour(kind))
    state["seasons"] = {
        "run_id": RID, "branch_id": ACTIVE, "saved_head_revision_id": "active-head",
        "source_tour_fingerprint": source,
        "seasons": [{"season_index": 0, "boundary_command_id": _boundary(kind),
                     "season_label": "2100/2101",
                     "leading_player": {"player_id": "3", "awarded_points": 100, "titles": 1},
                     "source_tour_fingerprint": source}],
    }
    state["season"] = fixture_signed_season(kind)
    routes["seasons"] = f"/admin/runs/run/branches/{ACTIVE}/calendar-tour/seasons"
    routes["season"] = routes["seasons"] + "/0"
    return state, routes


def fixture_report(root, database, identities, kind):
    database_hash = hashlib.sha256(database.read_bytes()).hexdigest()
    return {"schema_version": "prealpha_calendar_restart.v2", "tested_sha": SHA,
            "started_at_utc": "2026-12-12T10:00:00+00:00",
            "finished_at_utc": "2026-12-12T10:03:01+00:00", "elapsed_seconds": 181.0,
            "kind": kind, "status": "passed", "release_approved": False, "error": None,
            "source_before": SHA, "source_after": SHA,
            "configuration": {"calendar": fixture_clock(kind), "http_timeout_seconds": 120,
                              "scope": "post_pytest_read_only_process_reopening"},
            "database_source": {"path": database.relative_to(root.parent).as_posix(), "sha256": database_hash},
            "sqlite": {"main": {"path": database.relative_to(root.parent).as_posix(),
                                "sha256": database_hash, "bytes": database.stat().st_size}, "wal": None},
            "database_before_sha256": database_hash, "database_after_sha256": database_hash,
            "database_path_at_execution": str(database), "identities": identities, "processes": []}


def fixture_process(root, database, index, state):
    prefix = f"process-{index + 1}"
    source_name = "config/world_packages/official_fax_world/guard.txt"
    source_bytes = "synthetic input\n".encode()
    source_ref = artifact(root, prefix + "/" + source_name, source_bytes)
    manifest = {"schema_version": "prealpha_w30_source_files.v1",
                "source_directory": "config/world_packages/official_fax_world",
                "files": [{"path": source_name, "sha256": source_ref["sha256"], "bytes": len(source_bytes)}]}
    return {"index": index, "pid": 100 + index, "database_path": str(database), "platform": "linux",
            "base_url": f"http://127.0.0.1:{8000 + index}", "wait_succeeded": True,
            "returncode": 0, "termination_method": "SIGTERM",
            "started_at_utc": f"2026-12-12T10:0{index * 2}:00+00:00",
            "stopped_at_utc": f"2026-12-12T10:0{index * 2 + 1}:00+00:00",
            "source_files": put(root, prefix + "-sources.json", manifest),
            "log": artifact(root, prefix + f"/api-{8000 + index}.log", b"fixture process log\n"),
            "snapshot_sha256": hashed(state), "http": {}}


def fixture_captures(root, process, state, routes):
    index = process["index"]
    prefix = f"process-{index + 1}"
    for number, (role, body) in enumerate(state.items(), 1):
        capture = {"process_index": index, "method": "GET", "path": routes[role],
                   "url": process["base_url"] + routes[role], "request": None,
                   "status_code": 200, "response": body, "elapsed_seconds": 0.1}
        process["http"][role] = put(root, f"{prefix}/http-{number:04d}.json", capture)


def fixture(tmp_path, kind="worker"):
    component = tmp_path / "component"
    root, pytest_root = component / "restart", component / "pytest"
    root.mkdir(parents=True)
    directory = pytest_root / "exact_fixture_w80"
    directory.mkdir(parents=True)
    database = directory / ("matrix.db" if kind == "worker" else "final-week.sqlite")
    clock, identities = fixture_clock(kind), fixture_identities()
    task_views = seed_fixture_database(database, clock, identities, kind)
    state, routes = fixture_snapshot(identities, clock, task_views, kind)
    with sqlite3.connect(database) as db:
        saved = {v["revision_id"]: v for k, v in state.items() if k.startswith("revision:")}
        db.executemany("INSERT INTO branch_saved_revisions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                       [(RID, revision, row["content_hash"], row["revision_branch_id"],
                         row["sequence"], row["parent_revision_id"], row["kind"], row["payload_schema_version"],
                         json.dumps(row["change_summary"]), row["created_at"], row["content_hash_algorithm"])
                        for revision, row in saved.items()])
    report = fixture_report(root, database, identities, kind)
    for index in range(2):
        process = fixture_process(root, database, index, state)
        process["sqlite"] = deepcopy(report["sqlite"])
        fixture_captures(root, process, state, routes)
        report["processes"].append(process)
    persist(root, report)
    return root, report


def _mutate_http_processes(root, processes, role, change):
    for process in processes:
        ref = process["http"][role]
        capture = load(root, ref)
        change(capture)
        process["http"][role] = put(root, ref["path"], capture)
        states = {name: load(root, reference)["response"] for name, reference in process["http"].items()}
        process["snapshot_sha256"] = hashed(states)


def mutate_http(root, report, role, change):
    _mutate_http_processes(root, report["processes"], role, change)
    persist(root, report)


def mutate_first_process_http(root, report, role, change):
    _mutate_http_processes(root, report["processes"][:1], role, change)
    persist(root, report)


@pytest.mark.parametrize("kind", ["worker", "extension"])
def test_accepts_coherent_get_only_terminal_process_proof(tmp_path, kind):
    root, report = fixture(tmp_path, kind)
    assert validate_restart_report(root / "result.json", SHA, kind) == report


@pytest.mark.parametrize("kind", ["worker", "extension"])
def test_discovers_only_one_exact_w80_database_among_other_clocks(tmp_path, kind):
    root, _ = fixture(tmp_path, kind)
    database = discover_database(root.parent / "pytest", kind)
    second = database.parent.parent / "other_clock" / database.name
    second.parent.mkdir()
    shutil.copyfile(database, second)
    with sqlite3.connect(second) as db:
        db.execute("UPDATE runs SET metadata_json=?", (json.dumps({"run_calendar": {**CONFIG, "weeks_per_year": 52}}),))
    assert discover_database(root.parent / "pytest", kind) == database
    shutil.copyfile(database, second)
    with pytest.raises(ValueError, match="exactly one"):
        discover_database(root.parent / "pytest", kind)


@pytest.mark.parametrize("change, message", [
    (lambda r: r.update(tested_sha="c" * 40), "identity"),
    (lambda r: r.update(status="failed"), "identity"),
    (lambda r: r.update(kind="extension"), "identity"),
    (lambda r: r.update(release_approved=True), "release"),
    (lambda r: r.update(error="hidden failure"), "error"),
    (lambda r: r.update(source_after="c" * 40), "Source pin"),
    (lambda r: r["configuration"].update(http_timeout_seconds=240), "configuration"),
    (lambda r: r["processes"][1].update(pid=100), "distinct"),
    (lambda r: r["processes"][1].update(started_at_utc="2026-12-12T10:00:30+00:00"), "overlapped"),
    (lambda r: r["processes"][0].update(wait_succeeded=False), "stop"),
    (lambda r: r["processes"][0].update(returncode=99), "termination"),
    (lambda r: r["processes"][0].update(database_path="/another.sqlite"), "database"),
    (lambda r: r["processes"][0].update(base_url="https://example.invalid"), "loopback"),
    (lambda r: r.update(database_after_sha256="d" * 64), "SQLite bytes"),
])
def test_report_claims_cannot_override_actual_scope(tmp_path, change, message):
    root, report = fixture(tmp_path)
    change(report)
    with pytest.raises(ValueError, match=message):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.parametrize("base_url", [
    "http://example.invalid:8000",
    "http://127.0.0.1.example.invalid:8000",
    "http://localhost:8000",
    "http://user@127.0.0.1:8000",
    "http://user:secret@127.0.0.1:8000",
    "http://127.0.0.1",
    "http://127.0.0.1:not-a-port",
    "http://127.0.0.1:0",
    "http://127.0.0.1:65536",
    "http://127.0.0.1:-1",
    "http://127.0.0.1:08000",
    "http://127.0.0.1:8000:",
    "http://127.0.0.1:8000/",
    "http://127.0.0.1:8000/path",
    "http://127.0.0.1:8000?",
    "http://127.0.0.1:8000?query=1",
    "http://127.0.0.1:8000#",
    "http://127.0.0.1:8000#fragment",
    " http://127.0.0.1:8000",
    "\x00http://127.0.0.1:8000",
    "http://127.\t0.0.1:8000",
    "http://127.0.0.1:8000\n",
    "http://127.0.0.1:8000\r",
    "HTTP://127.0.0.1:8000",
    "https://127.0.0.1:8000",
    "http://[127.0.0.1:8000",
    None,
])
def test_rejects_noncanonical_or_nonlocal_process_origin(tmp_path, base_url):
    root, report = fixture(tmp_path)
    report["processes"][0]["base_url"] = base_url
    with pytest.raises(ValueError, match="Process URL is not loopback"):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.parametrize("port", [1, 65535])
def test_accepts_canonical_loopback_port_boundaries(tmp_path, port):
    root, report = fixture(tmp_path)
    for process in report["processes"]:
        process["base_url"] = f"http://127.0.0.1:{port}"
        _move_log(root, process, f"api-{port}.log")
        for role, ref in process["http"].items():
            capture = load(root, ref)
            capture["url"] = process["base_url"] + capture["path"]
            process["http"][role] = put(root, ref["path"], capture)
    assert validate_restart_report(persist(root, report), SHA, "worker") == report


@pytest.mark.parametrize("role, change, message", [
    ("run", lambda c: c["response"]["metadata_json"]["run_calendar"].update(season_count=3), "calendar"),
    ("branches", lambda c: c["response"]["run_branches"].pop(), "HEADs"),
    ("tour:branch-alt", lambda c: c["response"].update(saved=False), "Saved"),
    ("tour:branch", lambda c: c["response"]["state"]["week"].update(week=3), "position"),
    ("tour:branch-alt", lambda c: c["response"]["state"]["week"].update(week=80), "position"),
    ("tour:branch-alt", lambda c: c["response"].update(saved_completed_seasons=[]), "Closed-season"),
    ("history:branch-alt", lambda c: c["response"].update(has_more_older=True), "truncated"),
    ("history:branch-alt", lambda c: c["response"].update(total_count=100), "Incomplete"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"].clear(), "inventory"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0].update(state="active"), "Terminal"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0]["original_command"].update(seed=999), "Original"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0]["execution_calendar"].update(season_count=3), "calendar"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0]["progress_evidence"].update(kind="live_branch"), "frozen"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0].update(lease_expires_at_unix=999), "active"),
    ("revision:branch-alt:source-before", lambda c: c["response"]["payload"]["run"]["run_calendar"].update(season_count=9), "Saved payload hash"),
    ("season", lambda c: c["response"]["selected"]["editions"][0].update(edition_id="unrelated"), "Edition"),
    ("season", lambda c: c["response"]["selected"]["players"][0].update(awarded_points=0), "points"),
    ("run", lambda c: c.update(method="POST"), "GET-only"),
    ("run", lambda c: c.update(request={"mutate": True}), "GET-only"),
    ("run", lambda c: c.update(path="/run-containers/foreign"), "route"),
    ("run", lambda c: c.update(status_code=409), "phase/status"),
])
def test_rehashed_raw_documents_still_need_actual_positive_facts(tmp_path, role, change, message):
    root, report = fixture(tmp_path)
    mutate_http(root, report, role, change)
    with pytest.raises(ValueError, match=message):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_rehashing_one_phase_does_not_hide_changed_historical_content(tmp_path):
    root, report = fixture(tmp_path)
    mutate_first_process_http(root, report, "revision:branch-alt:source-before",
                              lambda c: c["response"]["payload"]["content"].update(fixture="changed"))
    with pytest.raises(ValueError, match="Saved payload hash"):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_rehashed_phase_only_response_drift_is_detected(tmp_path):
    root, report = fixture(tmp_path)
    mutate_first_process_http(root, report, "run",
                              lambda c: c["response"].update(display_name="phase-only drift"))
    with pytest.raises(ValueError, match="changed authenticated"):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_raw_artifact_byte_tamper_and_missing_capture_fail(tmp_path):
    root, report = fixture(tmp_path)
    ref = report["processes"][0]["http"]["run"]
    target = root / ref["path"]
    target.write_bytes(target.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="bytes changed"):
        validate_restart_report(root / "result.json", SHA, "worker")
    target.unlink()
    with pytest.raises(ValueError, match="missing"):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_database_escape_and_symlink_are_rejected(tmp_path, monkeypatch):
    root, report = fixture(tmp_path)
    report["database_source"]["path"] = "pytest/../../outside.sqlite"
    with pytest.raises(ValueError, match="escapes"):
        validate_restart_report(persist(root, report), SHA, "worker")
    root, report = fixture(tmp_path / "again")
    target = root / report["processes"][0]["http"]["run"]["path"]
    original = Path.is_symlink
    monkeypatch.setattr(Path, "is_symlink", lambda p: p == target or original(p))
    with pytest.raises(ValueError, match="Symlink"):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_terminal_original_clock_cannot_be_replaced_even_if_database_is_rehashed(tmp_path):
    root, report = fixture(tmp_path, "extension")
    database = root.parent / report["database_source"]["path"]
    with sqlite3.connect(database) as db:
        row = db.execute("SELECT payload_json FROM full_simulation_tasks WHERE parent_command_id='finish-original-run'").fetchone()
        payload = json.loads(row[0])
        payload["command"]["execution_calendar"]["season_count"] = 2
        db.execute("UPDATE full_simulation_tasks SET payload_json=? WHERE parent_command_id='finish-original-run'", (json.dumps(payload),))
    changed = hashlib.sha256(database.read_bytes()).hexdigest()
    report["database_source"]["sha256"] = changed
    report["database_before_sha256"] = report["database_after_sha256"] = changed
    with pytest.raises(ValueError, match="frozen calendar"):
        validate_restart_report(persist(root, report), SHA, "extension")


def test_changed_copied_source_bytes_are_not_accepted(tmp_path):
    root, report = fixture(tmp_path)
    manifest = load(root, report["processes"][1]["source_files"])
    source = root / "process-2" / manifest["files"][0]["path"]
    source.write_bytes(b"modified source\n")
    with pytest.raises(ValueError, match="Source copy bytes"):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_unclaimed_extra_http_role_is_not_hidden(tmp_path):
    root, report = fixture(tmp_path)
    row = report["processes"][0]
    row["http"]["unclaimed"] = deepcopy(row["http"]["run"])
    with pytest.raises(ValueError, match="Unexpected HTTP"):
        validate_restart_report(persist(root, report), SHA, "worker")


def test_relative_artifacts_validate_after_evidence_bundle_relocation(tmp_path):
    root, _ = fixture(tmp_path)
    moved = tmp_path / "moved"
    shutil.copytree(root.parent, moved)
    assert validate_restart_report(moved / "restart" / "result.json", SHA, "worker")["status"] == "passed"


def test_rehashed_detail_still_has_to_match_retained_database_hash(tmp_path):
    root, report = fixture(tmp_path)
    def rehash_detail(capture):
        detail = capture["response"]
        detail["payload"]["content"]["fixture"] = "forged historical payload"
        fields = {key: detail[key] for key in ("revision_id", "run_id", "sequence",
                  "parent_revision_id", "kind", "payload_schema_version", "payload", "change_summary")}
        detail["content_hash"] = saved_revision_content_hash(branch_id=detail["revision_branch_id"], **fields)
    mutate_http(root, report, "revision:branch-alt:source-before", rehash_detail)
    with pytest.raises(ValueError, match="Saved payload hash"):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("kind", ["worker", "extension"])
def test_shared_initial_revision_keeps_request_and_origin_distinct(tmp_path, kind):
    root, report = fixture(tmp_path, kind)
    documents = report["processes"][0]["http"]
    shared = load(root, documents["revision:branch-alt:initial"])["response"]
    original = load(root, documents["revision:branch:initial"])["response"]
    assert shared["content_hash"] == original["content_hash"]
    assert shared["revision_branch_id"] == original["branch_id"] == "branch"
    assert shared["branch_id"] == ACTIVE and shared["is_shared_revision"] is True
    assert validate_restart_report(root / "result.json", SHA, kind) == report


@pytest.mark.pr_critical
@pytest.mark.parametrize("kind", ["worker", "extension"])
@pytest.mark.parametrize("request_role, other", [
    ("revision:branch:initial", "revision:branch:original-head"),
    ("revision:branch:original-head", "revision:branch:initial"),
    ("revision:branch-alt:initial", "revision:branch-alt:active-head"),
    ("revision:branch-alt:active-head", "revision:branch-alt:initial"),
    ("revision:branch-alt:source-before", "revision:branch-alt:initial"),
    ("revision:branch-alt:source-before", "revision:branch-alt:active-head"),
    ("revision:branch-alt:initial", "revision:branch:initial"),
])
def test_valid_detail_for_another_request_cannot_answer_both_processes(tmp_path, kind, request_role, other):
    root, report = fixture(tmp_path, kind)
    replacement = load(root, report["processes"][0]["http"][other])["response"]
    # Leave the request URL, response hash and database intact. Supply the
    # same genuine but misplaced response in both snapshots and recompute their digests.
    mutate_http(root, report, request_role, lambda c: c.update(response=replacement))
    with pytest.raises(ValueError, match="Saved detail differs from requested"):
        validate_restart_report(root / "result.json", SHA, kind)


@pytest.mark.pr_critical
@pytest.mark.parametrize("role, updates, message", [
    ("revision:branch-alt:active-head", {"run_id": "foreign"}, "Saved detail"),
    ("revision:branch-alt:initial", {"is_shared_revision": False}, "shared flag"),
    ("revision:branch-alt:active-head", {"is_branch_head": 1}, "HEAD flag"),
    ("revision:branch-alt:active-head", {"content_hash_algorithm": "other"}, "hash algorithm"),
    ("history:branch-alt", {"run_id": "foreign"}, "History scope"),
    ("history:branch", {"branch_id": ACTIVE}, "History scope"),
    ("history:branch", {"next_before_sequence": 1}, "reachability"),
    ("history:branch", {"has_more_older": 0}, "truncated"),
    ("history:branch", {"total_count": 2.0}, "Incomplete"),
])
def test_rehashed_scope_and_type_substitutions(tmp_path, role, updates, message):
    root, report = fixture(tmp_path)
    mutate_http(root, report, role, lambda c: c["response"].update(updates))
    with pytest.raises(ValueError, match=message):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("updates, message", [
    ({"revision_branch_id": ACTIVE}, "origin"),
    ({"parent_revision_id": "active-head"}, "parent"),
    ({"sequence": True}, "sequence"),
    ({"sequence": 7}, "sequence"),
    ({"is_shared_revision": 1}, "shared flag"),
    ({"is_branch_head": True}, "HEAD flag"),
    ({"content_hash_algorithm": "other"}, "hash algorithm"),
])
def test_rehashed_index_fields_must_match_retained_lineage(tmp_path, updates, message):
    root, report = fixture(tmp_path, "extension")
    mutate_http(root, report, "history:branch-alt",
                lambda c: c["response"]["saved_revisions"][0].update(updates))
    with pytest.raises(ValueError, match=message):
        validate_restart_report(root / "result.json", SHA, "extension")


@pytest.mark.pr_critical
def test_shortened_history_cannot_elect_a_new_first_revision(tmp_path):
    root, report = fixture(tmp_path)
    for process in report["processes"]:
        del process["http"]["revision:branch:initial"]

    def truncate(capture):
        history = capture["response"]
        history["saved_revisions"].pop(0)
        history["total_count"] -= 1

    mutate_http(root, report, "history:branch", truncate)
    with pytest.raises(ValueError, match="complete retained parent chain"):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
def test_process_equality_is_type_sensitive(tmp_path):
    root, report = fixture(tmp_path)
    mutate_http(root, report, "run", lambda c: c["response"].update(audit_field=True))
    mutate_first_process_http(root, report, "run", lambda c: c["response"].update(audit_field=1))
    with pytest.raises(ValueError, match="changed authenticated"):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("extra, message", [
    (b'"revision_id": "active-head",', "Duplicate JSON field"),
    (b'"ignored": 1e500,', "Nonfinite"),
    (b'"ignored": NaN,', "Nonfinite"),
])
def test_ambiguous_raw_capture_is_rejected_after_rehash(tmp_path, extra, message):
    root, report = fixture(tmp_path)
    role = "revision:branch-alt:initial"
    refs = report["processes"][0]["http"]
    path = refs[role]["path"]
    raw = (root / path).read_bytes()
    marker = b'"response": {'
    assert raw.count(marker) == 1
    refs[role] = artifact(root, path, raw.replace(marker, marker + extra))
    with pytest.raises(ValueError, match=message):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("role, change, reason", [
    ("run", lambda c: c.update(process_index=bool(c["process_index"])), "phase/status"),
    ("run", lambda c: c.update(status_code=200.0), "phase/status"),
    ("run", lambda c: c.update(error="connection interrupted"), "capture reports an error"),
    ("run", lambda c: c.update(elapsed_seconds=False), "elapsed time"),
    ("run", lambda c: c.update(elapsed_seconds=-1), "elapsed time"),
    ("history:branch-alt", lambda c: c["response"]["saved_revisions"][1].update(kind="other"), "kind differs"),
    ("history:branch", lambda c: c["response"]["saved_revisions"][0].update(created_at="now"), "created_at"),
    ("history:branch-alt", lambda c: c["response"]["saved_revisions"][0].update(change_summary={"x": 1}),
     "change summary"),
    ("history:branch", lambda c: c["response"]["saved_revisions"][1].update(payload_schema_version="future"),
     "payload_schema_version"),
    ("revision:branch-alt:initial", lambda c: c["response"].update(created_at="then"), "created_at"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0].update(parent_command_id="another"), "task parent"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0].update(error="interrupted"), "task reports"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0]["current_week"].update(week=True), "Frozen task"),
    ("tasks:branch-alt", lambda c: c["response"]["tasks"][0]["original_command"].update(seed=231.0), "Original"),
    ("tour:branch", lambda c: c["response"]["state"]["week"].update(season_index=False), "sporting position"),
    ("tour:branch-alt", lambda c: c["response"].update(saved_completed_seasons=[False]), "Closed-season"),
    ("seasons", lambda c: c["response"]["seasons"][0].update(season_index=False), "Closed-season"),
])
def test_matching_bad_responses_in_both_processes_are_insufficient(tmp_path, role, change, reason):
    root, report = fixture(tmp_path)
    mutate_http(root, report, role, change)
    with pytest.raises(ValueError, match=reason):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (lambda report: report["processes"][1].update(index=True), "process index"),
    (lambda report: report["configuration"].update(http_timeout_seconds=120.0), "configuration"),
    (lambda report: report["identities"]["tasks"][0]["original_command"].update(seed=231.0), "identity"),
])
def test_equal_numeric_values_cannot_change_report_types(tmp_path, change, message):
    root, report = fixture(tmp_path)
    change(report)
    with pytest.raises(ValueError, match=message):
        validate_restart_report(persist(root, report), SHA, "worker")


def _swap_finalist_and_semifinalist(selected):
    # The total, multiset, champion and internal agreement between the
    # published individual rows and edition summary all remain unchanged.
    selected["editions"][0]["finalist_player_id"] = "1"
    by_player = {row["player_id"]: row for row in selected["players"]}
    by_player["1"].update(awarded_points=60, finals=1)
    by_player["2"].update(awarded_points=30, finals=0)
    assert sorted(row["awarded_points"] for row in by_player.values()) == [30, 30, 60, 100]


@pytest.mark.pr_critical
@pytest.mark.parametrize("kind", ["worker", "extension"])
@pytest.mark.parametrize("change, message", [
    (_swap_finalist_and_semifinalist, "Season finalist"),
    (lambda s: s["editions"][0].update(champion_player_id="2"), "Season champion"),
    (lambda s: s["players"][1].update(player_id="0"), "population"),
    (lambda s: s["players"][2].update(awarded_points=60.0), "Season points"),
    (lambda s: s["players"][2].update(finals=True), "Season finals"),
    (lambda s: s["players"][0].update(titles=1), "Season titles"),
    (lambda s: s.update(completed_edition_count=True), "Actual closed season"),
])
def test_season_must_identify_the_saved_final_even_when_totals_agree(tmp_path, kind, change, message):
    root, report = fixture(tmp_path, kind)
    mutate_http(root, report, "season", lambda c: change(c["response"]["selected"]))
    with pytest.raises(ValueError, match=message):
        validate_restart_report(root / "result.json", SHA, kind)


def _cup_case():
    tournament = fixture_knockout("worker")
    detail = {"payload": {"content": {"native_fork_runtime": {"state": {"tournaments": [tournament]}}}}}
    tour = {"players": [{"player_id": str(i)} for i in range(4)]}
    selected = fixture_signed_season("worker")["selected"]
    return tournament, detail, tour, selected


@pytest.mark.pr_critical
def test_match_order_entrants_and_side_are_independent():
    tournament, detail, tour, season = _cup_case()
    tournament["matches"].reverse()
    tournament["prepared_awards"].reverse()
    tournament["entrant_ids"].reverse()
    season["players"].reverse()
    for match in tournament["matches"]:
        result = match["result"]
        result["player_a_id"], result["player_b_id"] = result["player_b_id"], result["player_a_id"]
    check_restart_cup(detail, tour, season)


def _foreign_final(tournament):
    final = tournament["matches"][-1]["result"]
    final.update(player_b_id="1", loser_player_id="1")


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (lambda t: t["matches"].pop(), "Saved draw"),
    (lambda t: t["matches"][0].update(match_id=t["matches"][1]["match_id"]), "Saved draw"),
    (lambda t: t["matches"][1]["result"].update(match_id="other"), "match identity"),
    (lambda t: t["matches"][0]["result"].update(winner_player_id="0"), "match opponents"),
    (lambda t: t["matches"][0]["result"].update(player_a_id="1", loser_player_id="1"), "semifinals"),
    (lambda t: t["entrant_ids"].append("0"), "entrants"),
    (_foreign_final, "finalists"),
    (lambda t: t["prepared_policy"].update(semifinal=30.0), "points policy"),
    (lambda t: t["prepared_awards"][0].update(player_id="1"), "population"),
    (lambda t: t["prepared_awards"][0].update(reached_stage="semifinal"), "Saved stage"),
    (lambda t: t["prepared_awards"][0].update(main_points=30), "Saved points"),
])
def test_saved_draw_substitutions(change, message):
    tournament, detail, tour, season = _cup_case()
    change(tournament)
    with pytest.raises(ValueError, match=message):
        check_restart_cup(detail, tour, season)


@pytest.mark.pr_critical
def test_same_cup_twice_is_ambiguous():
    tournament, detail, tour, season = _cup_case()
    state = detail["payload"]["content"]["native_fork_runtime"]["state"]
    state["tournaments"].append(deepcopy(tournament))
    with pytest.raises(ValueError, match="repeated Saved cup"):
        check_restart_cup(detail, tour, season)


@pytest.mark.pr_critical
@pytest.mark.parametrize("role, change, reason", [
    ("tasks:branch-alt", lambda r: r["tasks"][0].update(calendar_revision_id="active-head"), "calendar revision"),
    ("season", lambda r: r["selected"].update(run_id="other"), "season scope"),
    ("season", lambda r: r["selected"]["players"][0].update(edition_appearances=True), "appearances"),
    ("season", lambda r: r["selected"].update(source_tour_fingerprint="e" * 64), "Tour fingerprint"),
    ("season", lambda r: r["selected"]["editions"][0].update(source_tournament_fingerprint="e" * 64),
     "Tournament fingerprint"),
    ("seasons", lambda r: r.update(branch_id="branch"), "season scope"),
    ("seasons", lambda r: r.update(saved_head_revision_id="source-before"), "Archive HEAD"),
    ("seasons", lambda r: r["seasons"][0].update(boundary_command_id="another"), "Season boundary"),
    ("seasons", lambda r: r["seasons"][0]["leading_player"].update(player_id="2"), "Archive leader"),
    ("seasons", lambda r: r.update(source_tour_fingerprint="e" * 64), "Tour fingerprint"),
    ("seasons", lambda r: r["seasons"][0].update(source_tour_fingerprint="e" * 64), "Tour fingerprint"),
    ("tour:branch-alt", lambda r: r["state"]["editions"][0].update(result_confirmed=1), "Tour state"),
])
def test_archive_and_tour_must_match_saved_source(tmp_path, role, change, reason):
    root, report = fixture(tmp_path, "extension")
    mutate_http(root, report, role, lambda c: change(c["response"]))
    with pytest.raises(ValueError, match=reason):
        validate_restart_report(root / "result.json", SHA, "extension")


@pytest.mark.pr_critical
def test_retained_task_error_cannot_disappear_in_clean_http(tmp_path):
    root, report = fixture(tmp_path)
    database = root.parent / report["database_source"]["path"]
    with sqlite3.connect(database) as db:
        payload = json.loads(db.execute("SELECT payload_json FROM full_simulation_tasks").fetchone()[0])
        updated = json.dumps({**payload, "error": "failed"})
        db.execute("UPDATE full_simulation_tasks SET payload_json=?", (updated,))
    changed = hashlib.sha256(database.read_bytes()).hexdigest()
    report["database_source"]["sha256"] = changed
    report["database_before_sha256"] = report["database_after_sha256"] = changed
    report["identities"]["tasks"][0]["payload_sha256"] = hashlib.sha256(updated.encode()).hexdigest()
    with pytest.raises(ValueError, match="Retained terminal task reports an error"):
        validate_restart_report(persist(root, report), SHA, "worker")


def _different_round(event):
    match = event["matches"][0]
    match["match_id"] = match["result"]["match_id"] = "worker-cup:round"


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (_different_round, "round IDs"),
    (lambda t: t.update(entrant_ids=dict.fromkeys(t["entrant_ids"])), "Saved entrants"),
    (lambda t: t["prepared_policy"].update(validity_weeks=52), "validity"),
])
def test_cup_requires_reviewed_rounds_validity_and_entrants(change, message):
    event, detail, tour, season = _cup_case()
    change(event)
    with pytest.raises(ValueError, match=message):
        check_restart_cup(detail, tour, season)


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (lambda t: t["matches"].reverse(), "match order"),
    (lambda t: t["entrant_ids"].reverse(), "match sides"),
    (lambda t: t["matches"][2].update(branch_id="branch"), "match scope"),
    (lambda t: t["matches"][0]["week"].update(season_index=False), "match week"),
    (lambda t: t["prepared_awards"][0].update(source_policy_fingerprint="a" * 64), "policy source"),
    (lambda t: t["prepared_awards"][3].update(source_tournament_fingerprint="a" * 64), "sporting source"),
    (lambda t: t.update(tournament_label="extra"), "sporting source"),
])
def test_frozen_sources_are_separate_from_order_independent_role_derivation(change, message):
    state, _ = fixture_snapshot(fixture_identities(), fixture_clock("worker"), [], "worker")
    detail = state["revision:branch-alt:active-head"]
    tour = state["tour:branch-alt"]
    selected = state["season"]["selected"]
    change(detail["payload"]["content"]["native_fork_runtime"]["state"]["tournaments"][0])
    check_restart_cup(detail, tour, selected)
    with pytest.raises(ValueError, match=message):
        check_cup_source(detail, tour, selected, state["seasons"])


def _side(database, suffix):
    return database.with_name(database.name + suffix)


def _bundle(component, database):
    def identify(path):
        return {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "path": path.relative_to(component).as_posix(), "bytes": path.stat().st_size}

    return {suffix: identify(_side(database, suffix))
            for suffix in ("", "-wal", "-shm") if _side(database, suffix).exists()}


def _with_wal(tmp_path, kind="worker"):
    root, report = fixture(tmp_path, kind)
    database = root.parent / report["database_source"]["path"]
    writer = tmp_path / "source.db"
    shutil.copyfile(database, writer)
    # Retain exactly one closed, coherent snapshot. Closing the writer
    # directly on the retained file could checkpoint the WAL on exit.
    with closing(sqlite3.connect(writer)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("PRAGMA user_version=7")
        for suffix in ("", "-wal", "-shm"):
            shutil.copyfile(_side(writer, suffix), _side(database, suffix))
        db.execute("PRAGMA user_version=8")
        shutil.copyfile(_side(writer, "-wal"), tmp_path / "later.wal")
    files = _bundle(root.parent, database)
    assert files["-wal"]["bytes"] > 0
    report["sqlite"] = {"main": files[""], "wal": files["-wal"]}
    for process in report["processes"]:
        process["sqlite"] = deepcopy(report["sqlite"])
    changed = files[""]["sha256"]
    report["database_source"]["sha256"] = changed
    report["database_before_sha256"] = report["database_after_sha256"] = changed
    persist(root, report)
    return root, report, database, files


@pytest.mark.pr_critical
@pytest.mark.parametrize("kind", ["worker", "extension"])
def test_wal_replay_is_repeatable_and_keeps_each_retained_file_unchanged(tmp_path, kind):
    root, report, database, files = _with_wal(tmp_path, kind)
    manifest = {row["path"]: row for row in files.values()}
    for _ in range(2):
        result = validate_restart_report(root / "result.json", SHA, kind, manifest=manifest)
        assert result == report
        assert _bundle(root.parent, database) == files


@pytest.mark.pr_critical
def test_same_main_and_later_wal_cannot_prove_a_read_only_reopen(tmp_path):
    root, report, database, files = _with_wal(tmp_path)
    shutil.copyfile(tmp_path / "later.wal", _side(database, "-wal"))
    newer = _bundle(root.parent, database)
    assert files[""] == newer[""] and files["-wal"]["sha256"] != newer["-wal"]["sha256"]
    manifest = {row["path"]: row for row in newer.values()}
    with pytest.raises(ValueError, match="main file or WAL"):
        validate_restart_report(root / "result.json", SHA, "worker", manifest=manifest)
    with pytest.raises(ValueError, match="main file or WAL"):
        record_retention(database, root.parent, {}, report["sqlite"])


def _component_reader(root, kind, files):
    command = {"id": "restart", "started_at_utc": "2026-12-12T09:59:59+00:00",
               "finished_at_utc": "2026-12-12T10:03:02+00:00", "elapsed_seconds": 183.0}
    path = persist(root.parent, {"evidence": {"restart": {"path": "restart/result.json"}}, "commands": [command]})
    reader = CalendarEvidence(path, SHA)
    reader.plan = {"restart_kind": kind}
    reader.execution_root = root.parent
    reader.files = {row["path"]: row for row in files.values()}
    for item in root.rglob("*"):
        if item.is_file():
            relative = item.relative_to(root.parent).as_posix()
            reader.files[relative] = {"path": relative, "sha256": hashlib.sha256(item.read_bytes()).hexdigest(),
                                      "bytes": item.stat().st_size}
    return reader


@pytest.mark.pr_critical
@pytest.mark.parametrize("missing", ["", "-wal", "-shm"])
def test_restart_entrypoint_must_use_component_manifest(tmp_path, missing):
    root, _, _, files = _with_wal(tmp_path)
    reader = _component_reader(root, "worker", files)
    reader.restart()
    assert reader.observed["restart"]["status"] == "passed"
    del reader.files[files[missing]["path"]]
    with pytest.raises(ValueError, match="component manifest"):
        reader.restart()


@pytest.mark.pr_critical
@pytest.mark.parametrize("phase", [0, 1])
def test_wal_must_be_accounted_for_after_each_process(tmp_path, phase):
    root, report, _, _ = _with_wal(tmp_path)
    report["processes"][phase]["sqlite"]["wal"] = None
    with pytest.raises(ValueError, match="main file or WAL"):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
def test_missing_shm_may_be_rebuilt_only_on_a_private_copy(tmp_path):
    root, report, database, _ = _with_wal(tmp_path)
    _side(database, "-shm").rename(tmp_path / "saved-index")
    assert validate_restart_report(root / "result.json", SHA, "worker") == report
    assert not _side(database, "-shm").exists()


@pytest.mark.pr_critical
def test_mixed_versions_and_unknown_journals_are_not_restart_proof(tmp_path):
    root, report = fixture(tmp_path)
    older = dict(report, schema_version="prealpha_calendar_restart.v1")
    with pytest.raises(ValueError, match="identity"):
        validate_restart_report(persist(root, older), SHA, "worker")
    database = root.parent / report["database_source"]["path"]
    _side(database, "-journal").write_bytes(b"unfinished")
    with pytest.raises(ValueError, match="rollback journal"):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
def test_same_size_wal_for_another_commit_is_not_interchangeable(tmp_path):
    root, _, database, files = _with_wal(tmp_path)
    replacement = tmp_path / "other.db"
    shutil.copyfile(database, replacement)
    with closing(sqlite3.connect(replacement)) as db:
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("PRAGMA user_version=9")
        for suffix in ("-wal", "-shm"):
            shutil.copyfile(_side(replacement, suffix), _side(database, suffix))
    newer = _bundle(root.parent, database)
    assert files[""] == newer[""]
    assert files["-wal"]["bytes"] == newer["-wal"]["bytes"]
    assert files["-wal"]["sha256"] != newer["-wal"]["sha256"]
    with pytest.raises(ValueError, match="main file or WAL"):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
def test_resealed_sqlite_receipts_still_require_integer_byte_counts(tmp_path):
    root, report, _, _ = _with_wal(tmp_path)
    for row in [report, *report["processes"]]:
        row["sqlite"]["wal"]["bytes"] = float(row["sqlite"]["wal"]["bytes"])
    with pytest.raises(ValueError, match="main file or WAL"):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("suffix", ["-wal", "-shm", "-journal"])
def test_restart_refuses_linked_companions_even_before_discovery(tmp_path, suffix):
    root, report = fixture(tmp_path)
    database = root.parent / report["database_source"]["path"]
    _side(database, suffix).symlink_to(tmp_path / "unavailable")
    with pytest.raises(ValueError, match="Symlink SQLite"):
        validate_restart_report(root / "result.json", SHA, "worker")


def _wrong_branch(event, tour):
    for obj in [event, *event["matches"]]:
        obj["branch_id"] = "branch"


def _wrong_week(event, tour):
    for obj in [event, *event["matches"]]:
        obj["week"]["week"] = 80


def _reseal_cup(event, tour, selected, archive):
    source = sporting_hash({k: v for k, v in event.items() if k != "prepared_awards"})
    for award in event["prepared_awards"]:
        award["source_tournament_fingerprint"] = source
    selected["editions"][0]["source_tournament_fingerprint"] = sporting_hash(event)
    for item in tour["state"]["editions"]:
        item["tournament_fingerprint"] = sporting_hash(event)
    for row in [selected, archive, archive["seasons"][0]]:
        row["source_tour_fingerprint"] = sporting_hash(tour["state"])


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (_wrong_branch, "tournament scope"),
    (_wrong_week, "cup week"),
    (lambda e, t: e.update(scope="sporting_exhibition_knockout_not_official"), "tournament authority"),
    (lambda e, t: t["state"]["editions"][0].update(result_confirmed=1), "uniquely confirmed"),
    (lambda e, t: t["state"]["editions"].extend(deepcopy(t["state"]["editions"])), "uniquely confirmed"),
    (lambda e, t: t["state"].update(branch_id="branch"), "Tour scope"),
])
def test_internal_consistency_is_insufficient_for_another_edition(change, message):
    state, _ = fixture_snapshot(fixture_identities(), fixture_clock("worker"), [], "worker")
    detail = state["revision:branch-alt:active-head"]
    tour, selected = state["tour:branch-alt"], state["season"]["selected"]
    source = detail["payload"]["content"]["native_fork_runtime"]["state"]
    event = source["tournaments"][0]
    change(event, tour)
    _reseal_cup(event, tour, selected, state["seasons"])
    source["tour"] = deepcopy(tour["state"])
    check_restart_cup(detail, tour, selected)
    with pytest.raises(ValueError, match=message):
        check_cup_source(detail, tour, selected, state["seasons"])


@pytest.mark.pr_critical
@pytest.mark.parametrize("role, change, reason", [
    ("seasons", lambda r: r["seasons"][0]["leading_player"].update(awarded_points=60), "champion points"),
    ("seasons", lambda r: r["seasons"][0]["leading_player"].update(titles=True), "champion titles"),
    ("season", lambda r: r["selected"].update(season_label="2099/2100"), "season label"),
    ("season", lambda r: r["selected"].update(next_season_index=1), "became a transition"),
    ("season", lambda r: r["selected"].update(closure_marker_fingerprint="e" * 64), "Closure fingerprint"),
    ("season", lambda r: r["selected"]["closing_ranking"]["rows"][0].update(points=60), "Closed ranking"),
])
def test_original_terminal_closure_survives_extension_without_reinterpretation(tmp_path, role, change, reason):
    root, report = fixture(tmp_path, "extension")
    mutate_http(root, report, role, lambda c: change(c["response"]))
    with pytest.raises(ValueError, match=reason):
        validate_restart_report(root / "result.json", SHA, "extension")


@pytest.mark.pr_critical
@pytest.mark.parametrize("kind, wrong, reason", [
    ("worker", None, "Signed W80 command"),
    ("worker", "finish-original-run", "Signed W80 command"),
    ("extension", None, "Original closure command"),
    ("extension", "move-to-next-season", "Original closure command"),
])
def test_two_consistent_claims_must_identify_the_actual_season_boundary(tmp_path, kind, wrong, reason):
    root, report = fixture(tmp_path, kind)
    mutate_http(root, report, "season", lambda c: c["response"]["selected"].update(boundary_command_id=wrong))
    mutate_http(root, report, "seasons", lambda c: c["response"]["seasons"][0].update(boundary_command_id=wrong))
    with pytest.raises(ValueError, match=reason):
        validate_restart_report(root / "result.json", SHA, kind)


@pytest.mark.pr_critical
@pytest.mark.parametrize("updates, reason", [
    ({"next_season_index": True}, "target season"),
    ({"closing_ranking": {}}, "Unexpected terminal closure"),
])
def test_worker_closes_by_transition_instead_of_the_extension_marker(tmp_path, updates, reason):
    root, report = fixture(tmp_path)
    mutate_http(root, report, "season", lambda c: c["response"]["selected"].update(updates))
    with pytest.raises(ValueError, match=reason):
        validate_restart_report(root / "result.json", SHA, "worker")


def _foreign_root(report):
    wrong = str(Path(report["database_path_at_execution"]).parent.parent.parent.parent /
                "other" / report["database_source"]["path"])
    report["database_path_at_execution"] = wrong
    for process in report["processes"]:
        process["database_path"] = wrong


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (_foreign_root, "execution root"),
    (lambda r: r.update(started_at_utc="2026-12-11T10:00:00+00:00"), "outside command"),
    (lambda r: r.update(finished_at_utc="2026-12-12T10:04:00+00:00"), "outside command"),
    (lambda r: r.update(elapsed_seconds=1), "Restart clocks disagree"),
    (lambda r: r.update(elapsed_seconds=190), "duration exceeds"),
    (lambda r: r.update(elapsed_seconds=True), "elapsed time"),
    (lambda r: r["processes"][0].update(started_at_utc="2026-12-12T09:59:59+00:00"), "probe interval"),
    (lambda r: r["processes"][1].update(platform="win32", termination_method="TerminateProcess", returncode=1),
     "platform"),
    (lambda r: r["processes"][1].update(log=r["processes"][0]["log"]), "log role"),
    (lambda r: r["processes"][1].update(source_files=r["processes"][0]["source_files"]), "input manifest role"),
])
def test_restart_is_bound_to_the_executed_component(tmp_path, change, message):
    root, report, _, files = _with_wal(tmp_path)
    change(report)
    persist(root, report)
    reader = _component_reader(root, "worker", files)
    with pytest.raises(ValueError, match=message):
        reader.restart()


@pytest.mark.pr_critical
def test_component_retains_the_original_execution_root_after_relocation(tmp_path):
    root, _, _, files = _with_wal(tmp_path)
    target = tmp_path / "moved"
    shutil.copytree(root.parent, target)
    reader = _component_reader(target / "restart", "worker", files)
    reader.execution_root = root.parent
    reader.restart()
    assert reader.observed["restart"]["status"] == "passed"
    del reader.files["restart/process-2/http-0001.json"]
    with pytest.raises(ValueError, match="Unmanifested restart artifact"):
        reader.restart()


@pytest.mark.pr_critical
def test_individually_plausible_get_times_must_fit_their_sequential_process(tmp_path):
    root, report = fixture(tmp_path)
    for role in ["run", "branches"]:
        mutate_http(root, report, role, lambda c: c.update(elapsed_seconds=35))
    with pytest.raises(ValueError, match="HTTP time exceeds"):
        validate_restart_report(root / "result.json", SHA, "worker")


def _move_log(root, process, name):
    previous = root / process["log"]["path"]
    moved = previous.rename(previous.with_name(name))
    process["log"]["path"] = moved.relative_to(root).as_posix()


@pytest.mark.pr_critical
@pytest.mark.parametrize("change", [
    {"elapsed_seconds": 365.0},
    {"finished_at_utc": "2026-12-13T10:03:02+00:00"},
    {"elapsed_seconds": True},
])
def test_command_clock_must_also_match_its_duration(tmp_path, change):
    root, _, _, files = _with_wal(tmp_path)
    reader = _component_reader(root, "worker", files)
    reader.report["commands"][-1].update(change)
    with pytest.raises(ValueError, match="command clocks|command duration"):
        reader.restart()


@pytest.mark.pr_critical
@pytest.mark.parametrize("name", ["unrelated.log", "api-8000.log"])
def test_restart_log_port_is_bound_to_the_actual_server(tmp_path, name):
    root, report = fixture(tmp_path)
    _move_log(root, report["processes"][1], name)
    with pytest.raises(ValueError, match="log role"):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("extra", [
    "process-2/http-9999.json", "process-1/api-8001.log", "process-2/extra.txt",
    "process-1/config/world_packages/official_fax_world/unused.txt", "process-3-sources.json",
])
def test_unclaimed_files_fail_even_if_the_outer_manifest_includes_them(tmp_path, extra):
    root, _, _, files = _with_wal(tmp_path)
    artifact(root, extra, b"{}")
    reader = _component_reader(root, "worker", files)
    assert "restart/" + extra in reader.files
    with pytest.raises(ValueError, match="file inventory"):
        reader.restart()


@pytest.mark.pr_critical
def test_two_processes_cannot_share_a_single_log_by_hard_link(tmp_path):
    root, report = fixture(tmp_path)
    first, second = [root / process["log"]["path"] for process in report["processes"]]
    assert first.read_bytes() == second.read_bytes()
    second.unlink()
    second.hardlink_to(first)
    with pytest.raises(ValueError, match="Nonprivate"):
        validate_restart_report(root / "result.json", SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("change, message", [
    (lambda doc: doc["files"].append(deepcopy(doc["files"][0])), "Duplicate"),
    (lambda doc: doc.update(schema_version="other"), "source format"),
    (lambda doc: doc["files"][0].update(bytes=float(doc["files"][0]["bytes"])), "source length"),
])
def test_matching_source_manifests_must_be_well_formed(tmp_path, change, message):
    root, report = fixture(tmp_path)
    for process in report["processes"]:
        ref = process["source_files"]
        doc = load(root, ref)
        change(doc)
        process["source_files"] = put(root, ref["path"], doc)
    with pytest.raises(ValueError, match=message):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
def test_renumbering_http_files_cannot_hide_a_different_order(tmp_path):
    root, report = fixture(tmp_path)
    captures = report["processes"][0]["http"]
    first, second = captures["run"], captures["branches"]
    left, right = load(root, first), load(root, second)
    captures["run"] = put(root, second["path"], left)
    captures["branches"] = put(root, first["path"], right)
    with pytest.raises(ValueError, match="HTTP evidence phase or order"):
        validate_restart_report(persist(root, report), SHA, "worker")


@pytest.mark.pr_critical
@pytest.mark.parametrize("suffix", ["", "-wal", "-shm"])
def test_retained_database_cannot_share_a_file_outside_the_bundle(tmp_path, suffix):
    root, _, database, _ = _with_wal(tmp_path)
    (tmp_path / "external").hardlink_to(database.with_name(database.name + suffix))
    with pytest.raises(ValueError, match="Nonprivate retained SQLite"):
        validate_restart_report(root / "result.json", SHA, "worker")


def _fixture_git(checkout, *args):
    # The caller may be running a Git hook with another index and worktree.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["HOME"] = env["XDG_CONFIG_HOME"] = str(checkout.parent)
    return subprocess.check_output(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args],
        cwd=checkout, env=env, timeout=10,
    ).decode().strip()


def _world_commits(checkout, name):
    checkout.mkdir()
    _fixture_git(checkout, "init", "--quiet", "--object-format=sha1")
    source = checkout / name
    source.parent.mkdir(parents=True)
    commits = []
    for value in (b"source", b"changed"):
        source.write_bytes(value)
        _fixture_git(checkout, "add", "--", name)
        _fixture_git(checkout, "commit", "--quiet", "-m", "Record synthetic input")
        commits.append(_fixture_git(checkout, "rev-parse", "HEAD"))
    return commits


@pytest.mark.pr_critical
def test_same_rewritten_world_in_both_processes_does_not_prove_the_source_commit(tmp_path):
    name = "config/world_packages/official_fax_world/guard.txt"
    checkout = tmp_path / "source"
    before, after = _world_commits(checkout, name)
    inputs = [f"restart/process-{index}/{name}" for index in (1, 2)]
    files = {path: artifact(tmp_path, path, b"source") for path in inputs}
    check_pinned_world(files, before, checkout=checkout)
    for path in inputs:
        files[path] = artifact(tmp_path, path, b"changed")
        with pytest.raises(ValueError, match="tested commit"):
            check_pinned_world(files, before, checkout=checkout)
    check_pinned_world(files, after, checkout=checkout)
    extra = f"restart/process-2/{name}.extra"
    files[extra] = artifact(tmp_path, extra, b"changed")
    with pytest.raises(ValueError, match="tested commit"):
        check_pinned_world(files, after, checkout=checkout)
    del files[extra]
    del files[inputs[0]]
    with pytest.raises(ValueError, match="tested commit"):
        check_pinned_world(files, after, checkout=checkout)
    with pytest.raises(ValueError, match="unavailable"):
        check_pinned_world(files, "0" * 40, checkout=checkout)
    with pytest.raises(ValueError, match="full commit SHA"):
        check_pinned_world(files, "HEAD", checkout=checkout)


@pytest.mark.pr_critical
def test_tree_oid_cannot_stand_in_for_the_commit_even_with_identical_files(tmp_path):
    name = "config/world_packages/official_fax_world/guard.txt"
    checkout = tmp_path / "source"
    _, commit = _world_commits(checkout, name)
    tree = _fixture_git(checkout, "rev-parse", "HEAD^{tree}")
    inputs = [f"restart/process-{index}/{name}" for index in (1, 2)]
    files = {path: artifact(tmp_path, path, b"changed") for path in inputs}
    check_pinned_world(files, commit, checkout=checkout)
    with pytest.raises(ValueError, match="identify a commit"):
        check_pinned_world(files, tree, checkout=checkout)


@pytest.mark.pr_critical
def test_export_attributes_cannot_hide_or_expand_real_world_inputs(tmp_path):
    package = "config/world_packages/official_fax_world/"
    checkout = tmp_path / "source"
    _world_commits(checkout, package + "guard.txt")
    rules = package + "guard.txt export-ignore\n" + package + "version.txt export-subst\n"
    entries = {"guard.txt": b"changed", "version.txt": b"$Format:%H$"}
    (checkout / ".gitattributes").write_bytes(rules.encode())
    (checkout / package / "version.txt").write_bytes(entries["version.txt"])
    _fixture_git(checkout, "add", ".gitattributes", package)
    _fixture_git(checkout, "commit", "--quiet", "-m", "Record export attributes")
    commit = _fixture_git(checkout, "rev-parse", "HEAD")
    files = {}
    for index in (1, 2):
        for filename, data in entries.items():
            path = f"restart/process-{index}/" + package + filename
            files[path] = artifact(tmp_path, path, data)
    check_pinned_world(files, commit, checkout=checkout)
    for index in (1, 2):
        del files[f"restart/process-{index}/" + package + "guard.txt"]
    with pytest.raises(ValueError, match="tested commit"):
        check_pinned_world(files, commit, checkout=checkout)
