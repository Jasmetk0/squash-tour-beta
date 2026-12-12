"""Record the small real HTTP/SQLite acceptance chain at one clean commit.

This source-process scenario complements the existing frozen Windows acceptance.
It does not certify release, exercise a frozen match, or replace history corruption
tests, complete regression, archive recovery or reference-PC measurements.
"""
from __future__ import annotations

import argparse
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import sqlite3
import subprocess
import sys
import time
import traceback


ROOT = Path(__file__).resolve().parents[1]
CHECK_IDS = (
    "empty_run", "manual_players", "standalone_match", "explicit_save",
    "process_restart", "historical_integrity",
)


@dataclass(frozen=True)
class HttpCall:
    method: str
    path: str
    payload: dict | None = None
    expected_status: int = 200


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_expected_sha(expected: str, actual: str) -> None:
    require(bool(re.fullmatch(r"[0-9a-f]{40}", expected)), "Expected a full lowercase commit SHA")
    require(actual == expected, "Checkout SHA differs from expected SHA")


def immutable_revision(detail: dict) -> dict:
    """The HEAD badge changes after Save; immutable revision fields may not."""
    require(isinstance(detail, dict) and "payload" in detail and "content_hash" in detail,
            "Missing immutable Saved revision evidence")
    return {key: value for key, value in detail.items() if key != "is_branch_head"}


def validate_replay(replay: dict) -> None:
    require(replay.get("replay_source") == "stored_authoritative_events",
            "Replay must read the stored authoritative events")
    events = replay.get("final_result", {}).get("rally_log", {}).get("events", [])
    require(isinstance(events, list) and len(events) > 20,
            "The actual match must retain a nontrivial rally log")


def _json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _git(*arguments: str) -> str:
    return subprocess.check_output(
        ["git", *arguments], cwd=ROOT, text=True, stderr=subprocess.PIPE,
    ).strip()


def _verify_source(expected: str) -> str:
    require(__debug__, "Acceptance must run without Python -O")
    actual = _git("rev-parse", "HEAD")
    validate_expected_sha(expected, actual)
    require(not _git("status", "--porcelain", "--untracked-files=normal"),
            "Acceptance requires a clean checkout, including untracked files")
    return actual


class Evidence:
    def __init__(self, output: Path, expected_sha: str):
        self.output = output
        self.counter = 0
        self.active_check = None
        self.started = time.perf_counter()
        self.report = {
            "schema_version": "prealpha_standalone_evidence.v1",
            "tested_sha": None,
            "expected_sha": expected_sha,
            "status": "pending",
            "source_mode": "production_http_sqlite_process",
            "command": [sys.executable, "-m", "tools.release_standalone",
                        "--expected-sha", expected_sha, "--output", str(output)],
            "started_at_utc": datetime.now(timezone.utc).isoformat(),
            "checks": {key: {"status": "pending", "evidence": []} for key in CHECK_IDS},
            "input": {"path": "input.json", "sha256": None},
            "configuration": {},
            "identities": {},
            "environment": {
                "platform": platform.platform(),
                "python": platform.python_version(),
                "logical_cpus": os.cpu_count(),
                "saved_storage_environment": os.environ.get("BETA_ENGINE_NEW_RUN_SAVED_STORAGE"),
            },
            "processes": [],
            "release_approved": False,
        }
        self.flush()

    def write(self, name: str, value: object) -> dict:
        data = _json_bytes(value)
        (self.output / name).write_bytes(data)
        return {"path": name, "sha256": hashlib.sha256(data).hexdigest()}

    def flush(self) -> None:
        temporary = self.output / "result.json.tmp"
        temporary.write_bytes(_json_bytes(self.report))
        temporary.replace(self.output / "result.json")

    @contextmanager
    def stage(self, name: str):
        self.active_check = name
        started = time.perf_counter()
        row = self.report["checks"][name]
        row["started_at_utc"] = datetime.now(timezone.utc).isoformat()
        self.flush()
        try:
            yield row
        except BaseException:
            row["status"] = "failed"
            raise
        else:
            row["status"] = "passed"
        finally:
            row["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
            row["elapsed_seconds"] = round(time.perf_counter() - started, 6)
            self.flush()

    def request(self, server, call: HttpCall):
        from tests.api.test_saved_revision_history_api import _request

        method, path, payload = call.method, call.path, call.payload
        status = call.expected_status

        self.counter += 1
        label = f"http-{self.counter:04d}.json"
        entry = {"check": self.active_check, "method": method, "url": server.base_url + path,
                 "request": payload}
        started = time.perf_counter()
        try:
            code, response = _request(method, server.base_url + path, payload)
            entry.update({"status_code": code, "response": response})
        except BaseException as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            entry["elapsed_seconds"] = round(time.perf_counter() - started, 6)
            reference = self.write(label, entry)
            with (self.output / "http.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps({**reference, "check": self.active_check,
                                         "method": method, "path": path,
                                         "status_code": entry.get("status_code")}) + "\n")
            if self.active_check:
                self.report["checks"][self.active_check]["evidence"].append(reference)
        require(code == status, f"{method} {path}: HTTP {code}, expected {status}")
        return response


def _authority_counts(database: Path) -> dict:
    from beta_engine.infrastructure.db.models import (
        AdoptedTournamentAuthorityModel, TournamentDrawAuthorityModel,
        TournamentDrawInputAuthorityModel, TournamentEntryFieldVersionModel,
        TournamentWildCardAuthorityModel, WeekSimulationScheduleModel,
    )

    models = (AdoptedTournamentAuthorityModel, TournamentDrawAuthorityModel,
              TournamentDrawInputAuthorityModel, TournamentEntryFieldVersionModel,
              TournamentWildCardAuthorityModel, WeekSimulationScheduleModel)
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as connection:
        counts = {}
        for model in models:
            table = model.__tablename__
            require(bool(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table)), "Unexpected table name")
            counts[table] = connection.execute('SELECT COUNT(*) FROM "' + table + '"').fetchone()[0]
    require(all(count == 0 for count in counts.values()),
            "Standalone flow unexpectedly created Calendar/Tournament authority")
    return counts


class StandaloneFlow:
    """One disposable Run, with explicit state carried between the six checks."""

    def __init__(self, evidence: Evidence):
        from beta_engine.application.standalone_match_service import StandaloneMatchWorkspace
        from tests.application.test_standalone_match_acceptance import _player

        self.evidence = evidence
        self.output = evidence.output
        self.database = self.output / "acceptance.sqlite"
        self.database_url = f"sqlite:///{self.database.as_posix()}"
        self.workspace_model = StandaloneMatchWorkspace
        self.players = [_player("P-A", "Player A", technique=82).model_dump(mode="json"),
                        _player("P-B", "Player B", technique=78).model_dump(mode="json")]
        self.fixture = {
            "schema_version": "prealpha_manual_pair_input.v1",
            "create_run": {"display_name": "Internal pre-alpha standalone acceptance"},
            "players": self.players, "seed": 777, "command_id": "release-standalone-match",
            "operator_label": "Internal pre-alpha acceptance",
            "audit_reason": "Verify explicit Save, process restart and immutable history",
        }
        evidence.report["input"] = evidence.write("input.json", self.fixture)
        self.servers = []

    def start(self, label: str):
        from tests.support.run_branch_archive_http import ColdApiServer

        directory = self.output / label
        directory.mkdir()
        server = ColdApiServer(database_url=self.database_url, directory=directory)
        self.servers.append(server)
        server.__enter__()
        self.evidence.report["processes"].append({
            "label": label, "pid": server.process.pid, "port": server.port,
            "log": str(Path(server.log.name).relative_to(self.output)),
        })
        return server

    @staticmethod
    def stop(server):
        server.__exit__(None, None, None)
        require(server.process.poll() is not None, "Backend process did not stop")

    def cleanup(self):
        for server in self.servers:
            process = getattr(server, "process", None)
            if process is not None and process.poll() is None:
                server.__exit__(None, None, None)

    def get(self, server, path):
        return self.evidence.request(server, HttpCall("GET", path))

    def post(self, server, path, body, status=200):
        return self.evidence.request(server, HttpCall("POST", path, body, expected_status=status))

    def empty_run(self, _row):
        self.first = self.start("first-process")
        run = self.post(self.first, "/run-containers", self.fixture["create_run"], status=201)
        self.rid, self.bid = run["run_id"], run["viewer_branch_id"]
        self.evidence.report["identities"].update(run_id=self.rid, branch_id=self.bid)
        require(run["status"] == "working", "New Run must start in Working")
        self.root = f"/admin/runs/{self.rid}/branches/{self.bid}/authoritative-simulation"
        self.history_path = f"/run-containers/{self.rid}/branches/{self.bid}/saved-revisions"
        self.history = self.get(self.first, self.history_path)
        require(len(self.history["saved_revisions"]) == 1, "Empty Run must have one initial Save")
        self.initial_id = self.history["saved_head_revision_id"]
        self.initial = self.get(self.first, self.history_path + "/" + self.initial_id)
        require(self.initial["parent_revision_id"] is None, "Initial Saved revision must be parentless")
        require(self.initial["payload"]["content"] == {}, "Initial Run must have empty content")
        require(self.get(self.first, self.root + "/standalone-match")["status"] == "empty",
                "Standalone scope must begin empty")
        self.evidence.report["identities"]["initial_revision_id"] = self.initial_id
        self.evidence.report["configuration"] = {
            "initial_saved_run": self.initial["payload"]["run"],
            "run_metadata": run["metadata_json"],
            "seed": self.fixture["seed"],
            "http_timeout_seconds": 120,
        }

    def manual_players(self, _row):
        one = self.post(self.first, self.root + "/standalone-match/players",
                        {"player": self.players[0]})
        require(one["status"] == "authoring", "First manual player must enter authoring state")
        self.workspace = self.workspace_model.model_validate_json(json.dumps(one["workspace"]))
        require([player.player_id for player in self.workspace.players] == ["P-A"],
                "First manual player differs from reviewed input")
        two = self.post(self.first, self.root + "/standalone-match/players", {
            "player": self.players[1], "expected_workspace_fingerprint": self.workspace.fingerprint,
        })
        require(two["status"] == "ready", "Exactly two manual players must be ready")
        self.workspace = self.workspace_model.model_validate_json(json.dumps(two["workspace"]))
        require([player.model_dump(mode="json") for player in self.workspace.players] == self.players,
                "Ready manual players differ from reviewed input")
        self.evidence.report["configuration"]["workspace_fingerprint"] = self.workspace.fingerprint
        require(self.get(self.first, self.history_path) == self.history,
                "Player authoring unexpectedly saved history")

    def standalone_match(self, row):
        played = self.post(self.first, self.root + "/standalone-match/simulate", {
            "command_id": self.fixture["command_id"],
            "expected_workspace_fingerprint": self.workspace.fingerprint,
            "seed": self.fixture["seed"], "operator_label": self.fixture["operator_label"],
            "audit_reason": self.fixture["audit_reason"],
        })
        require(played["status"] == "complete" and played["workspace"] is None,
                "Actual match did not complete")
        self.result = played["result"]
        require({self.result["winner_player_id"], self.result["loser_player_id"]} == {"P-A", "P-B"},
                "Actual match result must identify both reviewed players")
        require(bool(played["frozen_world_fingerprint"]), "Missing frozen InitialWorld proof")
        self.replay_path = self.root + "/match-replay?group_id=standalone-match-group-1"
        self.replay = self.get(self.first, self.replay_path)
        validate_replay(self.replay)
        require(self.get(self.first, self.history_path) == self.history,
                "Match execution unexpectedly saved HEAD")
        require(self.get(self.first, self.history_path + "/" + self.initial_id) == self.initial,
                "Match execution changed initial Saved revision")
        row["evidence"].append(self.evidence.write("authority-counts.json",
                                                   _authority_counts(self.database)))

    def explicit_save(self, _row):
        preview = self.get(self.first, self.root + "/save/preview")
        require(preview["can_save"] is True, "Explicit Save must be available")
        saved = self.post(self.first, self.root + "/save", {
            "expected_draft_version": preview["draft_version"],
            "expected_simulation_fingerprint": preview["simulation_fingerprint"],
        }, status=201)
        self.saved_id = saved["saved_revision"]["revision_id"]
        self.evidence.report["identities"]["saved_revision_id"] = self.saved_id
        require(self.saved_id != self.initial_id, "Save must create a new revision")
        require(saved["saved_revision"]["kind"] == "authoritative_simulation",
                "Save must capture authoritative simulation")
        require(saved["saved_revision"]["parent_revision_id"] == self.initial_id,
                "Played Save must descend from the initial revision")
        self.expected_history = self.get(self.first, self.history_path)
        require([item["revision_id"] for item in self.expected_history["saved_revisions"]]
                == [self.initial_id, self.saved_id], "Saved lineage must retain initial and played revisions")
        require(self.expected_history["saved_head_revision_id"] == self.saved_id, "Saved HEAD differs")
        self.expected_initial = self.get(self.first, self.history_path + "/" + self.initial_id)
        require(immutable_revision(self.expected_initial) == immutable_revision(self.initial),
                "Save rewrote initial immutable history")
        self.expected_saved = self.get(self.first, self.history_path + "/" + self.saved_id)
        content = self.expected_saved["payload"]["content"]
        require({"initial_world", "player_lifecycle", "player_sporting_state",
                 "player_health_state", "simulation_slot_match_state"} <= set(content),
                "Saved revision omits required sporting components")
        self.expected_state = self.get(self.first, self.root + "/standalone-match")
        require(self.expected_state["result"] == self.result, "Saved match result changed")
        require(self.get(self.first, self.replay_path) == self.replay,
                "Explicit Save changed stored replay")
        self.viewer_path = f"/viewer/runs/{self.rid}/official-context"
        self.expected_viewer = self.get(self.first, self.viewer_path)
        require(self.expected_viewer["saved_head_revision_id"] == self.saved_id,
                "Viewer must use saved HEAD")

    def process_restart(self, row):
        self.stop(self.first)
        require(self.database.is_file() and self.database.stat().st_size > 0,
                "Saved SQLite file is missing")
        self.second = self.start("restarted-process")
        reopened = self.get(self.second, f"/run-containers/{self.rid}")
        require(reopened["run_id"] == self.rid and reopened["viewer_branch_id"] == self.bid,
                "Fresh process did not reopen the same Run and Viewer Branch")
        row["evidence"].append(self.evidence.write("restart.json", {
            "first_process_terminated": self.first.process.poll() is not None,
            "first_pid": self.first.process.pid, "second_pid": self.second.process.pid,
            "database": self.database.name, "run_id": self.rid, "branch_id": self.bid,
        }))

    def historical_integrity(self, row):
        comparisons = {
            self.history_path: self.expected_history,
            self.history_path + "/" + self.initial_id: self.expected_initial,
            self.history_path + "/" + self.saved_id: self.expected_saved,
            self.root + "/standalone-match": self.expected_state,
            self.replay_path: self.replay,
            self.viewer_path: self.expected_viewer,
        }
        for path, expected in comparisons.items():
            require(self.get(self.second, path) == expected, "Restart changed evidence at " + path)
        # A second read also verifies that those historical reads did not alter history.
        require(self.get(self.second, self.history_path) == self.expected_history,
                "Historical reads changed lineage")
        self.stop(self.second)
        counts = _authority_counts(self.database)
        with closing(sqlite3.connect(self.database.as_uri() + "?mode=ro", uri=True)) as connection:
            integrity = [item[0] for item in connection.execute("PRAGMA integrity_check")]
        require(integrity == ["ok"], "SQLite integrity_check failed")
        row["evidence"].append(self.evidence.write("history-integrity.json", {
            "all_reopened_responses_equal": True, "initial_revision_unchanged": True,
            "sqlite_integrity_check": integrity, "authority_counts": counts,
            "database_bytes": self.database.stat().st_size,
        }))


def exercise(evidence: Evidence) -> None:
    flow = StandaloneFlow(evidence)
    try:
        for name in CHECK_IDS:
            with evidence.stage(name) as row:
                getattr(flow, name)(row)
    finally:
        flow.cleanup()


def run(expected_sha: str, output: Path) -> int:
    output = output.expanduser().resolve()
    require(output != ROOT and ROOT not in output.parents,
            "Evidence directory must be outside the source checkout")
    output.mkdir(parents=True, exist_ok=False)
    evidence = Evidence(output, expected_sha)
    try:
        evidence.report["tested_sha"] = _verify_source(expected_sha)
        exercise(evidence)
        _verify_source(expected_sha)
        require(all(row["status"] == "passed" for row in evidence.report["checks"].values()),
                "Every standalone check must execute")
        evidence.report["status"] = "passed"
        return_code = 0
    except (Exception, KeyboardInterrupt) as exc:
        evidence.report["status"] = "failed"
        evidence.report["failure"] = f"{type(exc).__name__}: {exc}"
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
        return_code = 1
    finally:
        evidence.report["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        evidence.report["elapsed_seconds"] = round(time.perf_counter() - evidence.started, 6)
        evidence.flush()
    print(json.dumps({"status": evidence.report["status"], "result": str(output / "result.json")}))
    return return_code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.expected_sha, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
