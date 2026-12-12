"""Adversarial restart-report guards. Synthetic documents are not runtime proof."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

import pytest

from beta_engine.domain.run_revisions import saved_revision_content_hash
from tools.release_calendar_restart import (
    discover_database, validate_restart_report,
)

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


def fixture(tmp_path, kind="worker"):
    component = tmp_path / "component"
    root, pytest_root = component / "restart", component / "pytest"
    root.mkdir(parents=True)
    directory = pytest_root / "exact_fixture_w80"
    directory.mkdir(parents=True)
    database = directory / ("matrix.db" if kind == "worker" else "final-week.sqlite")
    clock = {**CONFIG, "season_start_year_week": 80 if kind == "worker" else 79}
    old_clock = {**clock, "season_count": 2 if kind == "worker" else 1}
    specifications = [("native-full", "target_reached", 2, 1, 1)] if kind == "worker" else [
        ("open-last-week", "target_reached", 1, 0, 80),
        ("finish-original-run", "complete", 1, 0, 80),
        ("explicit-new-continuation", "target_reached", 2, 1, 1),
    ]
    identities = {"run_id": RID, "active_branch_id": ACTIVE,
                  "branches": [{"branch_id": "branch", "saved_head_revision_id": "original-head"},
                               {"branch_id": ACTIVE, "saved_head_revision_id": "active-head"}],
                  "tasks": [], "saved_revision_hashes": {}}
    task_views = []
    with sqlite3.connect(database) as db:
        db.execute("CREATE TABLE runs (run_id TEXT, metadata_json TEXT)")
        db.execute("CREATE TABLE run_branches (run_id TEXT, branch_id TEXT, saved_head_revision_id TEXT, forked_from_branch_id TEXT)")
        db.execute("CREATE TABLE full_simulation_tasks (run_id TEXT, task_id TEXT, branch_id TEXT, parent_command_id TEXT, payload_json TEXT)")
        db.execute("CREATE TABLE branch_saved_revisions (run_id TEXT, revision_id TEXT PRIMARY KEY, content_hash TEXT)")
        db.execute("INSERT INTO runs VALUES (?,?)", (RID, json.dumps({"run_calendar": clock})))
        for branch in identities["branches"]:
            bid = branch["branch_id"]
            db.execute("INSERT INTO run_branches VALUES (?,?,?,?)",
                       (RID, bid, branch["saved_head_revision_id"], "branch" if bid == ACTIVE else None))
        for index, (name, state, horizon, season, week) in enumerate(specifications):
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
                               "state": state, "original_command": command,
                               "execution_calendar": {**clock, "season_count": horizon},
                               "current_week": {"season_index": season, "week": week},
                               "progress_evidence": {"kind": "terminal_frozen"},
                               "lease_expires_at_unix": None, "needs_operator_action": False})
    state = {"run": {"run_id": RID, "metadata_json": {"run_calendar": clock}},
             "branches": {"run_branches": [{"run_id": RID, **b} for b in identities["branches"]]}}
    routes = {"run": "/run-containers/run", "branches": "/run-branches?run_id=run"}
    for branch in identities["branches"]:
        bid, head = branch["branch_id"], branch["saved_head_revision_id"]
        route = f"/admin/runs/run/branches/{bid}"
        history = f"/run-containers/run/branches/{bid}/saved-revisions"
        roles = {"tour:" + bid: route + "/calendar-tour",
                 "tasks:" + bid: route + "/authoritative-simulation/full-simulation/tasks",
                 "history:" + bid: history + "?limit=200"}
        routes.update(roles)
        state["tour:" + bid] = {"run_id": RID, "branch_id": bid, "saved_head_revision_id": head,
            "saved": True, "run_calendar": clock,
            "state": {"week": {"season_index": 1 if bid == ACTIVE else 0, "week": 1 if bid == ACTIVE else 2}},
            "saved_completed_seasons": [0] if bid == ACTIVE else [], "players": [{"player_id": str(i)} for i in range(4)]}
        state["tasks:" + bid] = {"tasks": task_views if bid == ACTIVE else []}
        revisions = ["initial", head] if bid != ACTIVE else ["initial", "source-before", "active-head"]
        if kind == "extension" and bid == ACTIVE:
            revisions.insert(2, "extended-source")
        state["history:" + bid] = {"saved_head_revision_id": head, "has_more_older": False,
                                  "total_count": len(revisions), "saved_revisions": [{"revision_id": r} for r in revisions]}
        for revision in revisions:
            role = f"revision:{bid}:{revision}"
            routes[role] = history + "/" + revision
            origin = "branch" if revision in {"initial", "original-head"} else ACTIVE
            sequence = {"initial": 1, "original-head": 2, "source-before": 2, "extended-source": 3,
                        "active-head": 4 if kind == "extension" else 3}[revision]
            parent = None if revision == "initial" else (
                "extended-source" if revision == "active-head" and kind == "extension" else
                "source-before" if revision in {"active-head", "extended-source"} else "initial")
            fields = {"revision_id": revision, "run_id": RID, "branch_id": origin,
                      "sequence": sequence, "parent_revision_id": parent, "kind": "manual_save",
                      "payload_schema_version": "fixture_saved.v1", "change_summary": {},
                      "payload": {"run": {"run_calendar": old_clock if revision in {"initial", "source-before"} else clock},
                                  "content": {"fixture": "guard-only"}}}
            content_hash = saved_revision_content_hash(**fields)
            state[role] = {**fields, "branch_id": bid, "revision_branch_id": origin, "content_hash": content_hash}
            identities["saved_revision_hashes"][revision] = content_hash
        for item in state["history:" + bid]["saved_revisions"]:
            item["content_hash"] = identities["saved_revision_hashes"][item["revision_id"]]
    state["seasons"] = {"seasons": [{"season_index": 0}]}
    state["season"] = {"run_id": RID, "branch_id": ACTIVE, "saved_head_revision_id": "active-head",
        "selected": {"season_index": 0, "weeks_per_season": 80, "completed_edition_count": 1,
                     "editions": [{"edition_id": "worker-cup" if kind == "worker" else "terminal-cup",
                                   "week": 79 if kind == "worker" else 80}],
                     "players": [{"awarded_points": n} for n in (30, 30, 60, 100)]}}
    routes["seasons"] = f"/admin/runs/run/branches/{ACTIVE}/calendar-tour/seasons"
    routes["season"] = routes["seasons"] + "/0"
    with sqlite3.connect(database) as db:
        db.executemany("INSERT INTO branch_saved_revisions VALUES (?,?,?)",
                       [(RID, revision, content_hash) for revision, content_hash in identities["saved_revision_hashes"].items()])
    database_hash = hashlib.sha256(database.read_bytes()).hexdigest()
    report = {"schema_version": "prealpha_calendar_restart.v1", "tested_sha": SHA,
              "kind": kind, "status": "passed", "release_approved": False, "error": None,
              "source_before": SHA, "source_after": SHA,
              "configuration": {"calendar": clock, "http_timeout_seconds": 120,
                                "scope": "post_pytest_read_only_process_reopening"},
              "database_source": {"path": database.relative_to(component).as_posix(), "sha256": database_hash},
              "database_before_sha256": database_hash, "database_after_sha256": database_hash,
              "database_path_at_execution": str(database),
              "identities": identities, "processes": []}
    for index in range(2):
        prefix = f"process-{index + 1}"
        source_name = "config/world_packages/official_fax_world/guard.txt"
        source_bytes = "synthetic input\n".encode()
        source_ref = artifact(root, prefix + "/" + source_name, source_bytes)
        manifest = {"schema_version": "prealpha_w30_source_files.v1",
                    "source_directory": "config/world_packages/official_fax_world",
                    "files": [{"path": source_name, "sha256": source_ref["sha256"], "bytes": len(source_bytes)}]}
        process = {"index": index, "pid": 100 + index, "database_path": str(database), "platform": "linux",
                   "base_url": f"http://127.0.0.1:{8000 + index}", "wait_succeeded": True,
                   "returncode": 0, "termination_method": "SIGTERM",
                   "started_at_utc": f"2026-12-12T10:0{index * 2}:00+00:00",
                   "stopped_at_utc": f"2026-12-12T10:0{index * 2 + 1}:00+00:00",
                   "source_files": put(root, prefix + "-sources.json", manifest),
                   "log": artifact(root, prefix + "/api.log", b"fixture process log\n"),
                   "snapshot_sha256": hashed(state), "http": {}}
        for number, (role, body) in enumerate(state.items(), 1):
            capture = {"process_index": index, "method": "GET", "path": routes[role],
                       "url": process["base_url"] + routes[role], "request": None,
                       "status_code": 200, "response": body, "elapsed_seconds": 0.1}
            process["http"][role] = put(root, f"{prefix}/http-{number:04d}.json", capture)
        report["processes"].append(process)
    persist(root, report)
    return root, report


def mutate_http(root, report, role, change, *, both=True):
    for process in report["processes"] if both else report["processes"][:1]:
        ref = process["http"][role]
        capture = load(root, ref)
        change(capture)
        process["http"][role] = put(root, ref["path"], capture)
        states = {name: load(root, reference)["response"] for name, reference in process["http"].items()}
        process["snapshot_sha256"] = hashed(states)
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
    mutate_http(root, report, "revision:branch-alt:source-before",
                lambda c: c["response"]["payload"]["content"].update(fixture="changed"), both=False)
    with pytest.raises(ValueError, match="Saved payload hash"):
        validate_restart_report(root / "result.json", SHA, "worker")


def test_rehashed_phase_only_response_drift_is_detected(tmp_path):
    root, report = fixture(tmp_path)
    mutate_http(root, report, "run",
                lambda c: c["response"].update(display_name="phase-only drift"), both=False)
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
