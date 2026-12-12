"""Small real W30 HTTP/SQLite journey with two physical application restarts.

This synthetic four-player fixture is not reference FAX, ATP or release approval.
Run with: python -m tools.release_w30 --expected-sha FULL_SHA --output NEW_DIRECTORY
"""

from __future__ import annotations

import argparse
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
import traceback

from tools.release_standalone import (
    Evidence, HttpCall, ROOT, _verify_source, immutable_revision, require,
)
from tools.release_w30_setup import FIXTURE, copy_world_sources, prepare

CHECK_IDS = (
    "setup", "sporting", "all_weeks", "process_restart", "season_transition",
    "explicit_save", "historical_integrity",
)


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def file_reference(path, root):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"path": path.relative_to(root).as_posix(), "sha256": digest}


def position(view):
    if view["schema_version"] == "calendar_continuation_inspection.v1":
        week = view["sporting_week"]
    else:
        require(view["schema_version"] == "calendar_tour_inspection.v1", "Unexpected week authority")
        week = view["state"]["week"]
    return week["season_index"], week["week"]


def require_saved_week(view, expected):
    require(view["saved"] is True, "Week observation must follow explicit Save")
    require(position(view) == expected, f"Unexpected sporting week: {position(view)} != {expected}")


def validate_moments(moments):
    observed = [(item["season_index"], item["week"]) for item in moments]
    require(observed == [(0, week) for week in range(1, 31)] + [(1, 1)],
            "Actual saved observations must cover every W30 week and Season 2 Week 1")


class W30Evidence(Evidence):
    def __init__(self, output, expected_sha):
        super().__init__(output, expected_sha)
        self.trace = []
        self.process_index = 0
        self.report.update({
            "schema_version": "prealpha_w30_evidence.v1",
            "checks": {key: {"status": "pending", "evidence": []} for key in CHECK_IDS},
            "command": [sys.executable, "-m", "tools.release_w30", "--expected-sha",
                        expected_sha, "--output", str(output)],
            "source_before": None, "source_after": None, "artifacts": {},
            "moments": [], "boundaries": [], "restart_events": [],
        })
        self.report["input"] = self.write("input.json", FIXTURE)
        self.flush()

    def request(self, server, call):
        try:
            return super().request(server, call)
        finally:
            path = self.output / f"http-{self.counter:04d}.json"
            record = json.loads(path.read_text(encoding="utf-8"))
            self.trace.append({
                "process_index": self.process_index, "method": call.method,
                "path": call.path, "status": record.get("status_code"),
                "record": file_reference(path, self.output),
            })
            self.report["artifacts"]["http_trace"] = self.write("http-trace.json", self.trace)
            self.flush()
            if call.method != "GET" or record["elapsed_seconds"] >= 2:
                print(json.dumps({"http": call.path, "status": record.get("status_code"),
                                  "seconds": record["elapsed_seconds"]}), flush=True)


class W30Flow:
    def __init__(self, evidence):
        self.evidence = evidence
        self.output = evidence.output
        self.database = self.output / "acceptance.sqlite"
        self.servers = []
        self.source_manifests = []
        self.command_number = 0
        self.inspection_number = 0

    def capture(self, name, value):
        reference = self.evidence.write(name + ".json", value)
        self.evidence.report["artifacts"][name] = reference
        check = self.evidence.active_check
        if check:
            self.evidence.report["checks"][check]["evidence"].append(reference)
        return reference

    def get(self, path):
        return self.evidence.request(self.server, HttpCall("GET", path))

    def post(self, path, body, status=200):
        return self.evidence.request(self.server, HttpCall("POST", path, body, status))

    def start(self):
        from tests.support.run_branch_archive_http import ColdApiServer

        index = len(self.servers)
        directory = self.output / f"process-{index + 1}"
        directory.mkdir()
        manifest = copy_world_sources(directory)
        if self.source_manifests:
            require(manifest == self.source_manifests[0], "Source files changed between processes")
        self.source_manifests.append(manifest)
        source_ref = self.capture(directory.name + "-source-files", manifest)
        if index == 0:
            self.evidence.report["artifacts"]["source_world_files"] = source_ref
        server = ColdApiServer(database_url=f"sqlite:///{self.database.as_posix()}", directory=directory)
        self.servers.append(server)
        server.__enter__()
        self.server = server
        self.evidence.process_index = index
        self.evidence.report["processes"].append({
            "index": index, "label": directory.name, "pid": server.process.pid,
            "port": server.port, "base_url": server.base_url,
            "log": Path(server.log.name).relative_to(self.output).as_posix(),
            "started_at_utc": timestamp(), "platform": sys.platform,
            "database_path": str(self.database), "source_files": source_ref,
        })

    def stop(self):
        self.server.__exit__(None, None, None)
        require(self.server.process.poll() is not None, "Application process did not stop")
        row = self.evidence.report["processes"][-1]
        row.update(stopped_at_utc=timestamp(), returncode=self.server.process.returncode,
                   wait_succeeded=True,
                   termination_method="TerminateProcess" if sys.platform == "win32" else "SIGTERM")
        row["log_sha256"] = file_reference(Path(self.server.log.name), self.output)["sha256"]

    def cleanup(self):
        for server in self.servers:
            process = getattr(server, "process", None)
            if process is not None and process.poll() is None:
                server.__exit__(None, None, None)

    def inspect_tour(self):
        self.view = self.get(self.tour)
        self.inspection_number += 1
        self.view_ref = self.capture(f"tour-inspection-{self.inspection_number:03d}", self.view)
        return self.view

    def observe(self, view, reference):
        require(view["saved"] is True, "Only Saved sporting weeks may be observed")
        season, week = position(view)
        self.evidence.report["moments"].append({
            "season_index": season, "week": week, "inspection": reference,
        })
        print(json.dumps({"saved_position": {"season_index": season, "week": week},
                          "head": view["saved_head_revision_id"]}), flush=True)

    def setup(self, _row):
        self.start()
        prepare(self)

    def sporting(self, _row):
        before = self.get(self.opening)
        request = {
            **FIXTURE["opening"], "expected_saved_head": self.head,
            "expected_initial_world_fingerprint": before["initial_world_fingerprint"],
            "entrant_ids": before["player_ids"], "operator_label": "Internal acceptance",
            "audit_reason": "Actual four-player opening knockout in Week 1",
        }
        played = self.post(self.opening + "/simulate", request, status=201)
        matches = played["knockout"]["matches"]
        require(len(matches) == 3, "Opening bracket must play three actual matches")
        require(all(match["result"]["rally_log"]["events"] for match in matches), "Missing actual rallies")
        self.capture("opening_played", played)
        proof = self.get(self.opening + "/save/preview")
        require(proof["can_save"] is True, "Opening match must permit explicit Save")
        saved = self.post(self.opening + "/save", {
            "expected_draft_version": proof["draft_version"],
            "expected_calendar_match_fingerprint": played["fingerprint"],
        }, status=201)
        self.head = saved["saved_revision"]["revision_id"]
        self.evidence.report["identities"]["opening_revision_id"] = self.head
        self.opening_revision = self.get(self.history + "/" + self.head)
        self.capture("opening_revision_before", self.opening_revision)
        view = self.get(self.continuation)
        require_saved_week(view, (0, 1))
        self.view, self.view_ref = view, self.capture("opening_saved", view)
        self.observe(view, self.view_ref)

    def sporting_advance(self):
        base = self.authority + "/calendar-sporting-week"
        command = {
            "command_id": "release-w30-week-1", "expected_saved_head": self.head,
            "expected_checkpoint_fingerprint": self.view["checkpoint_fingerprint"],
            "seed": FIXTURE["sporting_week_seed"], "operator_label": "Internal acceptance",
            "audit_reason": "Actual completed Week 1 to Week 2 sporting transition",
        }
        before = self.view_ref
        preview = self.post(base + "/preview", command)
        request = {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        receipt = self.post(base + "/commit", request, status=201)
        require(receipt == preview, "Sporting advance differs from the reviewed command")
        working = self.get(self.continuation)
        require(position(working) == (0, 2) and not working["saved"], "Week 2 must await manual Save")
        require(working["saved_head_revision_id"] == self.head, "Week advance implicitly saved")
        saved = self.post(self.continuation + "/save", {
            "expected_draft_version": working["draft_version"],
            "expected_calendar_sporting_fingerprint": receipt["checkpoint_fingerprint"],
        }, status=201)
        self.head = saved["saved_revision"]["revision_id"]
        after = self.get(self.continuation)
        require_saved_week(after, (0, 2))
        ref = self.capture("sporting-week-2", after)
        boundary = self.boundary("sporting_week", before, {
            "preview": preview, "request": request, "receipt": receipt,
        })
        self.finish_boundary(boundary, saved, after, ref)

    def boundary(self, kind, before, bodies):
        number = len(self.evidence.report["boundaries"]) + 1
        result = {"kind": kind, "before": before}
        for role, value in bodies.items():
            result[role] = self.capture(f"boundary-{number:02d}-{role}", value)
        return result

    def finish_boundary(self, boundary, saved, view, reference):
        number = len(self.evidence.report["boundaries"]) + 1
        boundary.update(save=self.capture(f"boundary-{number:02d}-save", saved), after=reference)
        self.evidence.report["boundaries"].append(boundary)
        self.observe(view, reference)
        self.evidence.flush()

    def tour_command(self, action, data=None, edition_id=None):
        self.command_number += 1
        return {
            "action": action, "command_id": f"release-w30-{action}-{self.command_number}",
            "edition_id": edition_id, "expected_saved_head": self.view["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": self.view["checkpoint_fingerprint"],
            "expected_tour_fingerprint": self.view["tour_fingerprint"],
            "seed": FIXTURE["tour_seed"], "operator_label": "Internal acceptance",
            "audit_reason": "Reviewed real small W30 Tour operation", "data": data or {},
        }

    def execute_tour(self, action, data=None, edition_id=None):
        command = self.tour_command(action, data, edition_id)
        preview = self.post(self.tour + "/preview", command)
        request = {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        receipt = self.post(self.tour + "/execute", request, status=201)
        self.inspect_tour()
        require(self.view["saved_head_revision_id"] == command["expected_saved_head"],
                "Tour execution implicitly created a Saved revision")
        require(self.view["saved"] is False, "Tour operation must await manual Save")
        return {"preview": preview, "request": request, "receipt": receipt}

    def save_tour(self):
        require(self.view["saved"] is False, "Explicit Save requires unsaved Tour work")
        previous = self.view["saved_head_revision_id"]
        saved = self.post(self.tour + "/save", {
            "expected_draft_version": self.view["draft_version"],
            "expected_calendar_tour_fingerprint": self.view["tour_fingerprint"],
        }, status=201)
        self.head = saved["saved_revision"]["revision_id"]
        require(self.head != previous, "Save must create a distinct revision")
        require(saved["saved_revision"]["parent_revision_id"] == previous, "Save broke parent lineage")
        self.inspect_tour()
        require(self.view["saved"] is True and self.view["saved_head_revision_id"] == self.head,
                "Explicit Save did not install its immutable revision")
        return saved

    def create_cup(self):
        source = FIXTURE["cup"]
        week = self.view["state"]["week"]
        data = {
            **source, "name": "Synthetic W30 four-player cup", "start_slot": 1,
            "week": {**week, "week": source["week"]},
            "announcement_week": {**week, "week": source["announcement_week"]},
        }
        self.execute_tour("create-edition", data)
        self.save_tour()

    def play_cup(self):
        edition = FIXTURE["cup"]["edition_id"]
        player_ids = [player["player_id"] for player in self.view["players"]]
        self.execute_tour("submit", {"player_ids": player_ids}, edition)
        for action in ("approve", "draw"):
            self.execute_tour(action, edition_id=edition)
        self.save_tour()
        self.execute_tour("play", edition_id=edition)
        self.save_tour()
        self.execute_tour("confirm-result", edition_id=edition)
        self.save_tour()
        evidence = self.view["edition_evidence"][edition]
        require(len(evidence["matches"]) == 3, "Cup must have three actual matches")
        require(all(match["rally_count"] > 0 for match in evidence["matches"]), "Cup rallies missing")
        require(sum(row["main_points"] for row in evidence["results"]) == 220, "Cup points differ")
        self.capture("cup_inspection", self.view)

    def week_transition(self, target):
        before = self.view_ref
        require_saved_week(self.view, (0, target - 1))
        bodies = self.execute_tour("transition")
        boundary = self.boundary("tour_week", before, bodies)
        saved = self.save_tour()
        require_saved_week(self.view, (0, target))
        self.finish_boundary(boundary, saved, self.view, self.view_ref)

    def all_weeks(self, _row):
        self.sporting_advance()
        self.inspect_tour()
        self.execute_tour("initialize")
        self.save_tour()
        self.create_cup()
        for week in range(3, 31):
            self.week_transition(week)
            if week == FIXTURE["cup"]["week"]:
                self.play_cup()
        require_saved_week(self.view, (0, 30))
        require(len(self.evidence.report["boundaries"]) == 29, "Every weekly boundary must execute")
        self.evidence.report["identities"]["w30_revision_id"] = self.head

    def read_history(self, suffix, prefix=""):
        paths = {
            "history": self.history + "?limit=200", "initial": self.history + "/" + self.initial_id,
            "saved": self.history + "/" + self.head,
            "opening_replay": self.opening + "/" + FIXTURE["opening"]["match_id"] + "/replay",
            "cup_replay": self.continuation + "/" + FIXTURE["cup"]["edition_id"] + ":final/replay",
        }
        values = {}
        for role, path in paths.items():
            values[role] = self.get(path)
            self.capture(prefix + role + "_" + suffix, values[role])
        history = values["history"]
        require(not history["has_more_older"], "History evidence must include the complete lineage")
        require(history["total_count"] == len(history["saved_revisions"]), "Truncated history")
        require(history["saved_head_revision_id"] == self.head, "Historical HEAD differs")
        require(values["opening_replay"]["exact_replay"] is True, "Opening replay failed")
        require(values["cup_replay"]["exact_replay"] is True, "Cup replay failed")
        require(immutable_revision(values["initial"]) == immutable_revision(self.initial_created),
                "Original empty Saved revision changed")
        return values

    def restart(self, before_role, after_role):
        previous = len(self.servers) - 1
        before = self.inspect_tour()
        before_ref = self.capture(before_role, before)
        self.stop()
        self.start()
        after = self.inspect_tour()
        after_ref = self.capture(after_role, after)
        require(after == before, "Cold process changed the Saved Tour")
        require(self.servers[previous].process.pid != self.server.process.pid, "Restart reused the process ID")
        self.evidence.report["restart_events"].append({
            "from_process": previous, "to_process": previous + 1,
            "previous_terminated": self.servers[previous].process.poll() is not None,
            "database": self.database.name, "database_path": str(self.database),
            "before": before_ref, "after": after_ref,
        })

    def process_restart(self, _row):
        self.w30_history = self.read_history("before", "w30_")
        self.restart("w30_before", "w30_reopened")
        require_saved_week(self.view, (0, 30))
        require(self.read_history("after", "w30_") == self.w30_history,
                "Restart changed W30 historical data or replay")

    def season_transition(self, _row):
        require_saved_week(self.view, (0, 30))
        before = self.view_ref
        bodies = self.execute_tour("season-transition")
        require(position(self.view) == (1, 1), "Actual Season Transition did not open Season 2 Week 1")
        require(bodies["receipt"]["impact"]["target_week"]["season_index"] == 1, "Wrong target season")
        require(bodies["receipt"]["impact"]["target_week"]["week"] == 1, "Wrong target week")
        self.final_boundary = self.boundary("season", before, bodies)

    def explicit_save(self, _row):
        saved = self.save_tour()
        require_saved_week(self.view, (1, 1))
        require(self.view["saved_completed_seasons"] == [0], "Season 1 must be genuinely closed")
        self.evidence.report["identities"]["saved_revision_id"] = self.head
        self.finish_boundary(self.final_boundary, saved, self.view, self.view_ref)
        validate_moments(self.evidence.report["moments"])
        require(len(self.evidence.report["boundaries"]) == 30, "All thirty boundaries must execute")
        self.final_history = self.read_history("before")
        content = self.final_history["saved"]["payload"]["content"]
        for key in ("calendar_tour_authority", "calendar_player_sporting_checkpoint"):
            week = content[key]["state"]["week"]
            require((week["season_index"], week["week"]) == (1, 1), "Saved content has a different week")
        self.season_list = self.get(self.tour + "/seasons")
        self.capture("season_list_before", self.season_list)
        require([item["season_index"] for item in self.season_list["seasons"]] == [0], "Archive closure missing")
        self.season = self.get(self.tour + "/seasons/0")
        self.capture("season_before", self.season)

    def historical_integrity(self, row):
        self.restart("final_before", "final_reopened")
        require_saved_week(self.view, (1, 1))
        require(self.read_history("after") == self.final_history, "Cold reopen changed history/replay")
        archive = self.get(self.tour + "/seasons")
        self.capture("season_list_after", archive)
        require(archive == self.season_list, "Cold reopen changed the closed season archive")
        detail = self.get(self.tour + "/seasons/0")
        self.capture("season_after", detail)
        require(detail == self.season, "Cold reopen changed closed season details")
        opening_id = self.evidence.report["identities"]["opening_revision_id"]
        opening = self.get(self.history + "/" + opening_id)
        self.capture("opening_revision_after", opening)
        require(immutable_revision(opening) == immutable_revision(self.opening_revision),
                "Later simulation or restart changed the original sporting Saved revision")
        old = self.get(self.history + "/" + self.evidence.report["identities"]["w30_revision_id"])
        self.capture("w30_saved_final", old)
        require(immutable_revision(old) == immutable_revision(self.w30_history["saved"]),
                "Season Transition changed its historical W30 Saved source")
        require(self.get(self.history + "?limit=200") == self.final_history["history"],
                "Historical reads changed lineage")
        self.stop()
        with closing(sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)) as connection:
            integrity = [item[0] for item in connection.execute("PRAGMA integrity_check")]
        require(integrity == ["ok"], "SQLite integrity_check failed")
        self.capture("sqlite_integrity", {"result": integrity})
        self.evidence.report["artifacts"]["database"] = file_reference(self.database, self.output)


def exercise(evidence):
    flow = W30Flow(evidence)
    try:
        for name in CHECK_IDS:
            with evidence.stage(name) as row:
                getattr(flow, name)(row)
            print(json.dumps({"check": name, "status": row["status"],
                              "seconds": row["elapsed_seconds"]}), flush=True)
    finally:
        flow.cleanup()


def source_identity(expected):
    return {"tested_sha": _verify_source(expected), "tracked_and_untracked_source_clean": True}


def run(expected_sha, output):
    output = output.expanduser().resolve()
    require(output != ROOT and ROOT not in output.parents, "Evidence must be outside the checkout")
    output.mkdir(parents=True, exist_ok=False)
    evidence = W30Evidence(output, expected_sha)
    try:
        require(__debug__, "W30 acceptance must run without Python -O")
        evidence.report["source_before"] = source_identity(expected_sha)
        evidence.report["tested_sha"] = evidence.report["source_before"]["tested_sha"]
        exercise(evidence)
        evidence.report["source_after"] = source_identity(expected_sha)
        require(all(row["status"] == "passed" for row in evidence.report["checks"].values()),
                "Every W30 stage must execute")
        evidence.report["status"], code = "passed", 0
    except (Exception, KeyboardInterrupt) as exc:
        evidence.report["status"], code = "failed", 1
        evidence.report["failure"] = f"{type(exc).__name__}: {exc}"
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
    finally:
        evidence.report["finished_at_utc"] = timestamp()
        evidence.report["elapsed_seconds"] = round(time.perf_counter() - evidence.started, 6)
        evidence.flush()
    print(json.dumps({"status": evidence.report["status"], "result": str(output / "result.json"),
                      "failure": evidence.report.get("failure")}), flush=True)
    return code


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.expected_sha, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
