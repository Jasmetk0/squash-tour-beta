"""Read-only process reopening evidence for retained W80 pytest databases.

The original API tests recreate apps/threads. This separate probe starts two
actual OS processes after pytest exits; it does not rerun or approve simulation.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import time
import traceback
from urllib.parse import quote, urlsplit

from beta_engine.domain.run_revisions import saved_revision_content_hash
from tools.release_calendar_cup import check_closed_boundary, check_cup_source, check_restart_cup
from tools.release_calendar_retention import check_inventory, check_retention, record_retention, retained_copy
from tools.release_standalone import ROOT, _json_bytes, _verify_source, require
from tools.release_w30_setup import copy_world_sources

SCHEMA = "prealpha_calendar_restart.v2"
CONTRACTS = {
    "worker": {"database": "matrix.db", "offset": 80, "edition": "worker-cup",
               "edition_week": 79, "tasks": {"native-full": ("target_reached", 2, 1, 1)}},
    "extension": {"database": "final-week.sqlite", "offset": 79, "edition": "terminal-cup",
                  "edition_week": 80, "tasks": {
                      "open-last-week": ("target_reached", 1, 0, 80),
                      "finish-original-run": ("complete", 1, 0, 80),
                      "explicit-new-continuation": ("target_reached", 2, 1, 1)}},
}


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fingerprint(value):
    return hashlib.sha256(_json_bytes(value)).hexdigest()


def safe_path(root, relative):
    require(isinstance(relative, str) and relative, "Missing artifact path")
    name = Path(relative)
    require(not name.is_absolute() and ".." not in name.parts, "Artifact escapes its root")
    current = root
    for part in name.parts:
        current /= part
        require(not current.is_symlink(), "Symlink artifact is not evidence")
    require(current.resolve().is_relative_to(root.resolve()), "Artifact escapes its root")
    require(current.is_file(), "Artifact is missing")
    return current


def reference(path, root):
    return {"path": path.relative_to(root).as_posix(), "sha256": digest(path)}


def _unique_fields(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "Duplicate JSON field in restart evidence")
        result[key] = value
    return result


def _finite(value):
    number = float(value)
    require(math.isfinite(number), "Nonfinite restart evidence")
    return number


def _parse_document(text):
    return json.loads(text, object_pairs_hook=_unique_fields, parse_float=_finite, parse_constant=_finite)


def _load_evidence(path):
    return _parse_document(path.read_text(encoding="utf-8"))


def _same_json(left, right):
    # Plain Python equality aliases false with zero and true with one.
    return _json_bytes(left) == _json_bytes(right)


def read_reference(root, ref, *, json_value=True):
    require(isinstance(ref, dict), "Missing artifact reference")
    path = safe_path(root, ref.get("path"))
    require(re.fullmatch(r"[a-f0-9]{64}", str(ref.get("sha256"))) is not None, "Invalid artifact hash")
    require(digest(path) == ref["sha256"], "Artifact bytes changed")
    return _load_evidence(path) if json_value else path


def calendar(kind, seasons=2):
    return {"schema_version": "run_calendar.v1", "weeks_per_year": 80,
            "season_start_year_week": CONTRACTS[kind]["offset"],
            "start_year": 2100, "season_count": seasons}


def _read_run_identity(connection, kind):
    runs = connection.execute("SELECT run_id, metadata_json FROM runs").fetchall()
    found = [(rid, _parse_document(metadata).get("run_calendar")) for rid, metadata in runs]
    matching = [(rid, clock) for rid, clock in found if clock and clock.get("weeks_per_year") == 80]
    require(len(matching) == 1, "Expected exactly one retained W80 Run")
    rid, clock = matching[0]
    require(rid == "run" and _same_json(clock, calendar(kind)), "Retained Run has another calendar")
    return rid


def _read_branch_identity(connection, rid):
    branches = connection.execute(
        "SELECT branch_id, saved_head_revision_id, forked_from_branch_id FROM run_branches WHERE run_id=? ORDER BY branch_id",
        (rid,),
    ).fetchall()
    require(len(branches) == 2, "Expected original and active fork Branches")
    require(any(bid == "branch" and origin is None for bid, _, origin in branches), "Original Branch missing")
    forks = [bid for bid, _, origin in branches if bid != "branch" and origin == "branch"]
    require(len(forks) == 1, "Expected exactly one native fork")
    return branches, forks[0]


def _read_task_identity(row, rid, active, kind):
    task_id, bid, parent, payload = row
    value = _parse_document(payload)
    require(bid == active and parent in CONTRACTS[kind]["tasks"], "Unexpected retained task")
    expected_state, horizon, season, week = CONTRACTS[kind]["tasks"][parent]
    command = value["command"]
    require((command["run_id"], command["branch_id"], command["command_id"]) == (rid, bid, parent), "Task scope mismatch")
    require(value["state"] == expected_state, "Retained task is not terminal")
    require(value.get("error") is None, "Retained terminal task reports an error")
    require(_same_json(command["execution_calendar"], calendar(kind, horizon)), "Task's frozen calendar changed")
    target = None if parent == "finish-original-run" else {"season_index": season, "week": week}
    require(_same_json(command["target_week"], target), "Task's original target changed")
    return {"task_id": task_id, "branch_id": bid, "parent_command_id": parent,
            "original_command": command, "state": value["state"],
            "payload_sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest()}


def database_identity(database, kind):
    """Discover IDs without writes; sporting authority is read again over HTTP."""
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.execute("PRAGMA query_only=ON")
        require(connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity failed")
        rid = _read_run_identity(connection, kind)
        branches, active = _read_branch_identity(connection, rid)
        rows = connection.execute(
            "SELECT task_id, branch_id, parent_command_id, payload_json FROM full_simulation_tasks WHERE run_id=? ORDER BY task_id",
            (rid,),
        ).fetchall()
        tasks = [_read_task_identity(row, rid, active, kind) for row in rows]
        require({t["parent_command_id"] for t in tasks} == set(CONTRACTS[kind]["tasks"]), "Required retained tasks missing")
        require(len(tasks) == len(CONTRACTS[kind]["tasks"]), "Duplicate retained task")
        saved_hashes = dict(connection.execute(
            "SELECT revision_id, content_hash FROM branch_saved_revisions WHERE run_id=? ORDER BY revision_id",
            (rid,),
        ).fetchall())
    return {"run_id": rid, "active_branch_id": active,
            "branches": [{"branch_id": bid, "saved_head_revision_id": head} for bid, head, _ in branches],
            "tasks": tasks, "saved_revision_hashes": saved_hashes}


def _is_w80(database):
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        rows = connection.execute("SELECT metadata_json FROM runs").fetchall()
    return any(_parse_document(row[0]).get("run_calendar", {}).get("weeks_per_year") == 80 for row in rows)


def _inspect_retained(pytest_root, kind, manifest=None):
    require(kind in CONTRACTS, "Unknown restart kind")
    require(pytest_root.is_dir() and not pytest_root.is_symlink(), "Missing or symlink pytest root")
    candidates = []
    for path in pytest_root.rglob(CONTRACTS[kind]["database"]):
        checked = safe_path(pytest_root, path.relative_to(pytest_root).as_posix())
        with retained_copy(checked, pytest_root.parent, manifest) as (database, files):
            if _is_w80(database):
                identity = database_identity(database, kind)
                lineage = _retained_lineage(database, identity["run_id"])
                candidates.append((checked, identity, lineage, files))
    require(len(candidates) == 1, "Expected exactly one retained fixture database")
    return candidates[0]


def discover_database(pytest_root, kind):
    return _inspect_retained(pytest_root, kind)[0]


def paths_for(identity):
    rid = quote(identity["run_id"], safe="")
    return "/run-containers/" + rid, "/admin/runs/" + rid


def _selected_revisions(history, branch, identity):
    bid = branch["branch_id"]
    ids = [row["revision_id"] for row in history["saved_revisions"]]
    require(ids and len(ids) == len(set(ids)) and history["has_more_older"] is False, "History is truncated or duplicated")
    selected = {ids[0], branch["saved_head_revision_id"]}
    selected.update(t["original_command"]["expected_revision_id"] for t in identity["tasks"] if t["branch_id"] == bid)
    require(selected <= set(ids), "Task source is outside reachable history")
    return sorted(selected)


def snapshot(read, identity):
    run_root, admin_root = paths_for(identity)
    result = {"run": read("run", run_root),
              "branches": read("branches", "/run-branches?run_id=" + quote(identity["run_id"], safe=""))}
    for branch in identity["branches"]:
        bid = branch["branch_id"]
        encoded = quote(bid, safe="")
        route = admin_root + "/branches/" + encoded
        history_path = run_root + "/branches/" + encoded + "/saved-revisions"
        result["tour:" + bid] = read("tour:" + bid, route + "/calendar-tour")
        result["tasks:" + bid] = read("tasks:" + bid, route + "/authoritative-simulation/full-simulation/tasks")
        history = read("history:" + bid, history_path + "?limit=200")
        result["history:" + bid] = history
        for revision in _selected_revisions(history, branch, identity):
            key = "revision:" + bid + ":" + revision
            result[key] = read(key, history_path + "/" + quote(revision, safe=""))
    route = admin_root + "/branches/" + quote(identity["active_branch_id"], safe="") + "/calendar-tour"
    result["seasons"] = read("seasons", route + "/seasons")
    result["season"] = read("season", route + "/seasons/0")
    return result


def _check_run_snapshot(value, identity, kind):
    rid = identity["run_id"]
    require(value["run"]["run_id"] == rid, "HTTP Run identity differs")
    require(_same_json(value["run"]["metadata_json"]["run_calendar"], calendar(kind)), "HTTP Run calendar differs")
    branches = value["branches"]["run_branches"]
    require({b["branch_id"]: b["saved_head_revision_id"] for b in branches} ==
            {b["branch_id"]: b["saved_head_revision_id"] for b in identity["branches"]}, "HTTP Branch HEADs differ")
    require(len(branches) == len(identity["branches"]), "Duplicate HTTP Branch")
    require(all(b["run_id"] == rid for b in branches), "Foreign Branch in HTTP response")


def _check_branch_tour(value, branch, identity, kind):
    rid, active = identity["run_id"], identity["active_branch_id"]
    bid, head = branch["branch_id"], branch["saved_head_revision_id"]
    view = value["tour:" + bid]
    require((view["run_id"], view["branch_id"], view["saved_head_revision_id"]) == (rid, bid, head), "Tour scope differs")
    require(view["saved"] is True and _same_json(view["run_calendar"], calendar(kind)), "Tour must be Saved on extended calendar")
    week = view["state"]["week"]
    position = (1, 1) if bid == active else (0, 2)
    require(_same_json((week["season_index"], week["week"]), position), "Unexpected sporting position")
    require(_same_json(view["saved_completed_seasons"], [0] if bid == active else []), "Closed-season state differs")
    require(len(view["players"]) == 4, "Fixture population differs")


def _check_saved_detail(detail, identity, branch, requested):
    # The origin of a shared revision may differ from the requested Branch.
    # Both the route and the returned envelope must identify the request.
    require((detail["run_id"], detail["branch_id"], detail["revision_id"]) ==
            (identity["run_id"], branch["branch_id"], requested),
            "Saved detail differs from requested Run, Branch or revision")
    require(isinstance(detail["payload"], dict) and re.fullmatch(r"[a-f0-9]{64}", detail["content_hash"]), "Malformed Saved detail")
    fields = {key: detail[key] for key in ("revision_id", "run_id", "sequence",
              "parent_revision_id", "kind", "payload_schema_version", "payload", "change_summary")}
    actual_hash = saved_revision_content_hash(branch_id=detail["revision_branch_id"], **fields)
    require(actual_hash == detail["content_hash"] == identity["saved_revision_hashes"].get(detail["revision_id"]),
            "Saved payload hash differs from retained database")


def _check_branch_history(value, branch, identity, kind):
    bid, head = branch["branch_id"], branch["saved_head_revision_id"]
    history = value["history:" + bid]
    require((history["run_id"], history["branch_id"]) == (identity["run_id"], bid), "History scope differs")
    require(history["saved_head_revision_id"] == head and history["next_before_sequence"] is None,
            "History HEAD or reachability differs")
    items = history["saved_revisions"]
    require(type(history["total_count"]) is int and history["total_count"] == len(items), "Incomplete history")
    require(items[-1]["revision_id"] == head, "Incomplete history")
    for item in items:
        expected = identity["saved_revision_hashes"][item["revision_id"]]
        require(item["content_hash"] == expected, "History index differs from retained Saved hashes")
    for requested in _selected_revisions(history, branch, identity):
        detail = value["revision:" + bid + ":" + requested]
        _check_saved_detail(detail, identity, branch, requested)
    current = value["revision:" + bid + ":" + head]
    require(_same_json(current["payload"]["run"]["run_calendar"], calendar(kind)), "Saved HEAD horizon differs")


def _check_terminal_task(task, stored, identity, kind):
    rid, bid = identity["run_id"], stored["branch_id"]
    parent = stored["parent_command_id"]
    state, horizon, season, week_number = CONTRACTS[kind]["tasks"][parent]
    require((task["run_id"], task["branch_id"], task["state"]) == (rid, bid, state), "Terminal task scope/state changed")
    require(task["parent_command_id"] == parent, "Terminal task parent differs")
    require(task["error"] is None, "Terminal task reports an error")
    require(task["calendar_revision_id"] == stored["original_command"]["expected_revision_id"],
            "Terminal task calendar revision differs")
    require(_same_json(task["original_command"], stored["original_command"]), "Original task command changed")
    require(_same_json(task["execution_calendar"], calendar(kind, horizon)), "Terminal task calendar changed")
    require(_same_json(task["current_week"], {"season_index": season, "week": week_number}), "Frozen task position changed")
    require(task["progress_evidence"]["kind"] == "terminal_frozen", "Terminal evidence is not frozen")
    require(task["lease_expires_at_unix"] is None and task["needs_operator_action"] is False, "Terminal task became active")
    return horizon


def _check_branch_tasks(value, branch, identity, kind):
    bid = branch["branch_id"]
    tasks_by_id = {t["task_id"]: t for t in identity["tasks"]}
    tasks = value["tasks:" + bid]["tasks"]
    expected = [t for t in identity["tasks"] if t["branch_id"] == bid]
    require({t["task_id"] for t in tasks} == {t["task_id"] for t in expected} and len(tasks) == len(expected), "HTTP task inventory differs")
    for task in tasks:
        stored = tasks_by_id[task["task_id"]]
        horizon = _check_terminal_task(task, stored, identity, kind)
        source = value["revision:" + bid + ":" + stored["original_command"]["expected_revision_id"]]
        require(_same_json(source["payload"]["run"]["run_calendar"], calendar(kind, horizon)), "Task source clock was rewritten")


def _check_signed_season(value, identity, kind):
    rid, active = identity["run_id"], identity["active_branch_id"]
    require(_same_json([s["season_index"] for s in value["seasons"]["seasons"]], [0]), "Closed-season inventory differs")
    season = value["season"]
    head = next(b["saved_head_revision_id"] for b in identity["branches"] if b["branch_id"] == active)
    require((season["run_id"], season["branch_id"], season["saved_head_revision_id"]) == (rid, active, head), "Season scope differs")
    selected = season["selected"]
    clock = selected["season_index"], selected["weeks_per_season"], selected["completed_edition_count"]
    require(_same_json(clock, (0, 80, 1)), "Actual closed season missing")
    editions = selected["editions"]
    require(len(editions) == 1, "Wrong played Edition")
    expected = CONTRACTS[kind]["edition"], CONTRACTS[kind]["edition_week"]
    require(_same_json((editions[0]["edition_id"], editions[0]["week"]), expected), "Wrong played Edition")
    require(sum(p["awarded_points"] for p in selected["players"]) == 220, "Closed season points differ")
    detail = value["revision:" + active + ":" + head]
    tour = value["tour:" + active]
    check_restart_cup(detail, tour, selected)
    check_cup_source(detail, tour, selected, value["seasons"])
    check_closed_boundary(detail, selected, kind)


def check_snapshot(value, identity, kind):
    _check_run_snapshot(value, identity, kind)
    for branch in identity["branches"]:
        _check_branch_tour(value, branch, identity, kind)
        _check_branch_history(value, branch, identity, kind)
        _check_branch_tasks(value, branch, identity, kind)
    _check_signed_season(value, identity, kind)


def require_loopback_base_url(value):
    """Require the canonical local origin of the HTTP acceptance server."""
    require(isinstance(value, str), "Process URL is not loopback")
    try:
        parts = urlsplit(value)
        port = parts.port
    except ValueError as exc:
        raise ValueError("Process URL is not loopback") from exc
    require((parts.scheme, parts.hostname) == ("http", "127.0.0.1"), "Process URL is not loopback")
    require(port is not None and 1 <= port <= 65535, "Process URL is not loopback")
    require(parts.netloc == f"127.0.0.1:{port}", "Process URL is not loopback")
    require((parts.path, parts.query, parts.fragment) == ("", "", ""), "Process URL is not loopback")
    require(parts.geturl() == value, "Process URL is not loopback")


def validate_restart_report(path: Path, expected_sha: str, kind: str, *, manifest=None) -> dict:
    try:
        return _validate_report(Path(path), expected_sha, kind, manifest)
    except (KeyError, TypeError, IndexError, sqlite3.Error) as exc:
        raise ValueError(f"Malformed restart evidence: {exc}") from exc


def _read_report(path, expected_sha, kind):
    require(kind in CONTRACTS, "Unknown restart kind")
    require(re.fullmatch(r"[a-f0-9]{40}", expected_sha) is not None, "Expected full commit SHA")
    root = path.parent.resolve()
    require(not path.is_symlink(), "Symlink report")
    report = _load_evidence(path)
    require((report["schema_version"], report["tested_sha"], report["kind"], report["status"]) ==
            (SCHEMA, expected_sha, kind, "passed"), "Restart report identity/status differs")
    require(report["release_approved"] is False and report["error"] is None, "Invalid release or error claim")
    require(report["source_before"] == report["source_after"] == expected_sha, "Source pin changed")
    expected = {"calendar": calendar(kind), "http_timeout_seconds": 120,
                "scope": "post_pytest_read_only_process_reopening"}
    require(_same_json(report["configuration"], expected), "Restart configuration differs")
    return root, report


def _retained_lineage(database, run_id):
    # Reconstruct the parent chain independently of the reported identities.
    # Cover metadata for interior revisions even when no detail GET was requested.
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT revision_id, branch_id, sequence, parent_revision_id, kind, payload_schema_version, "
            "change_summary_json, created_at, content_hash_algorithm "
            "FROM branch_saved_revisions WHERE run_id=?", (run_id,)
        )
        return {row["revision_id"]: row for row in rows}


def _verify_metadata(item, record):
    for name in ("kind", "payload_schema_version", "created_at"):
        require(item[name] == record[name], f"Saved {name} differs")
    expected = _parse_document(record["change_summary_json"])
    require(_same_json(item["change_summary"], expected), "Saved change summary differs")
    require(item["content_hash_algorithm"] == record["content_hash_algorithm"] == "sha256", "Saved hash algorithm differs")


def _verify_entry(item, branch, record):
    origin, parent = record["branch_id"], record["parent_revision_id"]
    require((item["revision_branch_id"], item["parent_revision_id"]) == (origin, parent),
            "Saved origin or parent differs")
    require(type(item["sequence"]) is int and item["sequence"] == record["sequence"], "Saved sequence differs")
    require(item["is_branch_head"] is (item["revision_id"] == branch["saved_head_revision_id"]),
            "Saved HEAD flag differs")
    require(item["is_shared_revision"] is (origin != branch["branch_id"]), "Saved shared flag differs")
    _verify_metadata(item, record)


def _verify_lineage(state, identity, lineage):
    for branch in identity["branches"]:
        bid = branch["branch_id"]
        history = state["history:" + bid]
        previous = None
        for item in history["saved_revisions"]:
            rid = item["revision_id"]
            record = lineage[rid]
            require(record["parent_revision_id"] == previous, "Saved history is not the complete retained parent chain")
            _verify_entry(item, branch, record)
            previous = rid
        for rid in _selected_revisions(history, branch, identity):
            _verify_entry(state["revision:" + bid + ":" + rid], branch, lineage[rid])


def _check_retained_database(root, report, kind, manifest):
    dbref = report["database_source"]
    require(Path(dbref["path"]).parts[0] == "pytest", "Database is outside retained pytest evidence")
    database = read_reference(root.parent, dbref, json_value=False)
    require(database.name == CONTRACTS[kind]["database"], "Wrong source database name")
    executed_database = Path(report["database_path_at_execution"])
    relative_parts = Path(dbref["path"]).parts
    require(executed_database.is_absolute() and executed_database.parts[-len(relative_parts):] == relative_parts,
            "Recorded database path is not the retained fixture")
    found, identity, lineage, files = _inspect_retained(root.parent / "pytest", kind, manifest)
    require(found == database, "Ambiguous database provenance")
    require(report["database_before_sha256"] == report["database_after_sha256"] == dbref["sha256"], "Probe modified SQLite bytes")
    require(_same_json(report["identities"], identity), "Retained database identity differs")
    check_retention(report, files)
    return identity, executed_database, lineage


def _check_process_identity(process, index, executed_database):
    require(type(process["pid"]) is int and process["pid"] > 0, "Invalid process identity")
    require(type(process["index"]) is int and process["index"] == index, "Invalid process index")
    require(process["database_path"] == str(executed_database) and process["wait_succeeded"] is True, "Process database/stop differs")
    require(type(process["returncode"]) is int, "Missing process completion")
    expected_codes = (1,) if process["platform"] == "win32" else (0, -15)
    require(process["returncode"] in expected_codes, "Unexpected process termination")
    require_loopback_base_url(process["base_url"])
    method = "TerminateProcess" if process["platform"] == "win32" else "SIGTERM"
    require(process["termination_method"] == method, "Wrong process termination method")


def _check_process_chronology(process, previous_stop):
    start, stop = (datetime.fromisoformat(process[k]) for k in ("started_at_utc", "stopped_at_utc"))
    require(start.tzinfo is not None and stop.tzinfo is not None and stop > start, "Invalid process chronology")
    require(previous_stop is None or start >= previous_stop, "Processes overlapped")
    return stop


def _check_source_names(manifest):
    require(manifest["schema_version"] == "prealpha_w30_source_files.v1", "Unexpected World source format")
    require(manifest["source_directory"] == "config/world_packages/official_fax_world", "Missing World source copies")
    rows = manifest["files"]
    require(isinstance(rows, list) and rows, "Missing World source copies")
    paths = [row["path"] for row in rows]
    require(paths == sorted(set(paths)), "Duplicate or unordered World sources")
    require(all(type(row["bytes"]) is int for row in rows), "Invalid World source length")


def _check_process_sources(root, process, index, source_manifest):
    log = read_reference(root, process["log"], json_value=False)
    port = urlsplit(process["base_url"]).port
    require(log == root / f"process-{index + 1}/api-{port}.log", "Wrong restart log role")
    require(process["source_files"]["path"] == f"process-{index + 1}-sources.json", "Wrong input manifest role")
    manifest = read_reference(root, process["source_files"])
    _check_source_names(manifest)
    for item in manifest["files"]:
        require(item["path"].startswith(manifest["source_directory"] + "/"), "Foreign source copy")
        copied = safe_path(root, f"process-{index + 1}/" + item["path"])
        require(digest(copied) == item["sha256"] and copied.stat().st_size == item["bytes"], "Source copy bytes differ")
    require(source_manifest is None or _same_json(manifest, source_manifest), "Process source inputs changed")
    return manifest


def _check_capture(capture, process, route):
    require(capture["method"] == "GET" and capture["request"] is None, "Restart probe must be GET-only")
    require(capture["path"] == route and capture["url"] == process["base_url"] + route, "HTTP route/process differs")
    index, status = capture["process_index"], capture["status_code"]
    require(type(index) is int and index == process["index"], "HTTP phase/status differs")
    require(type(status) is int and status == 200, "HTTP phase/status differs")
    require(capture.get("error") is None, "HTTP capture reports an error")
    elapsed = capture["elapsed_seconds"]
    require(type(elapsed) in (float, int) and elapsed >= 0, "Invalid HTTP elapsed time")


def _read_process_snapshot(root, process, identity, kind):
    records = process["http"]
    require(isinstance(records, dict) and records, "Missing raw HTTP evidence")
    consumed = set()
    elapsed = []

    def read(role, route):
        require(role not in consumed, "Repeated HTTP evidence role")
        consumed.add(role)
        capture = read_reference(root, records[role])
        prefix = f"process-{process['index'] + 1}/http-"
        require(re.fullmatch(prefix + r"[0-9]{4}\.json", records[role]["path"]), "Wrong HTTP evidence phase")
        _check_capture(capture, process, route)
        elapsed.append(capture["elapsed_seconds"])
        return capture["response"]

    state = snapshot(read, identity)
    require(consumed == set(records), "Unexpected HTTP evidence roles")
    opened = datetime.fromisoformat(process["started_at_utc"])
    stopped = datetime.fromisoformat(process["stopped_at_utc"])
    require(sum(elapsed) <= (stopped - opened).total_seconds() + 1, "HTTP time exceeds process duration")
    check_snapshot(state, identity, kind)
    require(fingerprint(state) == process["snapshot_sha256"], "Snapshot fingerprint differs")
    return state


def _validate_report(path, expected_sha, kind, manifest):
    root, report = _read_report(path, expected_sha, kind)
    identity, executed_database, lineage = _check_retained_database(root, report, kind, manifest)
    processes = report["processes"]
    require(len(processes) == 2 and len({p["pid"] for p in processes}) == 2, "Two distinct processes required")
    phases, previous_stop, source_manifest = [], None, None
    for index, process in enumerate(processes):
        _check_process_identity(process, index, executed_database)
        check_retention(process, report["sqlite"])
        previous_stop = _check_process_chronology(process, previous_stop)
        source_manifest = _check_process_sources(root, process, index, source_manifest)
        phases.append(_read_process_snapshot(root, process, identity, kind))
    require(_json_bytes(phases[0]) == _json_bytes(phases[1]), "Process restart changed authenticated state")
    _verify_lineage(phases[0], identity, lineage)
    check_inventory(root, processes, source_manifest, phases[0].keys())
    return report


class Probe:
    def __init__(self, output, report):
        self.output, self.report = output, report

    def write(self, name, value):
        path = self.output / name
        path.write_bytes(_json_bytes(value))
        return reference(path, self.output)

    def flush(self):
        self.write("result.json", self.report)

    def process(self, database, identity, index):
        from tests.api.test_saved_revision_history_api import _request
        from tests.support.run_branch_archive_http import ColdApiServer

        directory = self.output / f"process-{index + 1}"
        directory.mkdir()
        sources = copy_world_sources(directory)
        row = {"index": index, "database_path": str(database), "platform": sys.platform,
               "started_at_utc": stamp(), "http": {},
               "source_files": self.write(f"process-{index + 1}-sources.json", sources)}
        self.report["processes"].append(row)
        server = ColdApiServer(database_url=f"sqlite:///{database.as_posix()}", directory=directory)
        try:
            server.__enter__()
            row.update(pid=server.process.pid, base_url=server.base_url)

            def read(role, path):
                began = time.perf_counter()
                capture = {"process_index": index, "method": "GET", "path": path,
                           "url": server.base_url + path, "request": None}
                try:
                    code, response = _request("GET", capture["url"])
                    capture.update(status_code=code, response=response)
                except BaseException as exc:
                    capture["error"] = f"{type(exc).__name__}: {exc}"
                    raise
                finally:
                    capture["elapsed_seconds"] = round(time.perf_counter() - began, 6)
                    name = f"process-{index + 1}/http-{len(row['http']) + 1:04d}.json"
                    row["http"][role] = self.write(name, capture)
                    self.flush()
                require(code == 200, f"GET {path}: HTTP {code}")
                return response

            state = snapshot(read, identity)
            check_snapshot(state, identity, self.report["kind"])
            row["snapshot_sha256"] = fingerprint(state)
        finally:
            process = getattr(server, "process", None)
            if process is not None:
                if process.poll() is None:
                    server.__exit__(None, None, None)
                require(process.poll() is not None, "Backend process did not stop")
                row.update(stopped_at_utc=stamp(), returncode=process.returncode, wait_succeeded=True,
                           termination_method="TerminateProcess" if sys.platform == "win32" else "SIGTERM",
                           log=reference(Path(server.log.name), self.output))
            self.flush()


def run(expected_sha, pytest_root, kind, output):
    output, pytest_root = output.expanduser().absolute(), pytest_root.expanduser().absolute()
    require(not output.exists() and not output.is_symlink(), "Use a new restart output directory")
    require(not pytest_root.is_symlink(), "Symlink pytest root is not evidence")
    require(pytest_root.name == "pytest" and pytest_root.parent.resolve() == output.parent.resolve(),
            "Restart output and retained pytest directory must be siblings")
    require(not output.resolve().is_relative_to(ROOT) and not pytest_root.resolve().is_relative_to(ROOT),
            "Evidence must be outside the checkout")
    output.mkdir(parents=True)
    output, pytest_root = output.resolve(), pytest_root.resolve()
    started = time.perf_counter()
    report = {"schema_version": SCHEMA, "tested_sha": expected_sha, "kind": kind, "status": "running",
              "release_approved": False, "error": None, "processes": [], "started_at_utc": stamp(),
              "configuration": {"calendar": calendar(kind), "http_timeout_seconds": 120,
                                "scope": "post_pytest_read_only_process_reopening"}}
    probe = Probe(output, report)
    try:
        report["source_before"] = _verify_source(expected_sha)
        database, identity, _, files = _inspect_retained(pytest_root, kind)
        report["sqlite"] = files
        report["database_source"] = reference(database, output.parent)
        report["database_path_at_execution"] = str(database)
        report["database_before_sha256"] = digest(database)
        report["identities"] = identity
        for index in range(2):
            probe.process(database, report["identities"], index)
            record_retention(database, output.parent, report["processes"][index], files)
        report["database_after_sha256"] = digest(database)
        report["source_after"] = _verify_source(expected_sha)
        report["status"] = "passed"
        probe.flush()
        validate_restart_report(output / "result.json", expected_sha, kind)
        code = 0
    except (Exception, KeyboardInterrupt) as exc:
        report.update(status="failed", error=f"{type(exc).__name__}: {exc}")
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
        code = 1
    finally:
        report.update(finished_at_utc=stamp(), elapsed_seconds=round(time.perf_counter() - started, 6))
        probe.flush()
    print(json.dumps({"status": report["status"], "kind": kind, "error": report["error"],
                      "result": str(output / "result.json")}), flush=True)
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--pytest-root", type=Path, required=True)
    parser.add_argument("--kind", choices=tuple(CONTRACTS), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.expected_sha, args.pytest_root, args.kind, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
