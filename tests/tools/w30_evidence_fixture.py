"""Synthetic validator-contract data only; never executable acceptance evidence.

The production adapter supplies actual HTTP/MatchEngine results in Actions.
These tiny records isolate evidence rejection rules, including a real SQLite file.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from tools.release_evidence import json_digest
from tools.release_w30_evidence import CALENDAR, CHECKS, SCHEMA
from tools.release_w30_setup import FIXTURE

SHA = "a" * 40


class W30Fixture:
    def __init__(self, root: Path):
        self.root = root
        self.path = root / "result.json"
        self.trace = []
        self.roles = {}
        self.counter = 0
        self.ids = {
            "run_id": "test-run", "branch_id": "test-branch",
            "initial_revision_id": "initial", "opening_revision_id": "opening",
            "w30_revision_id": "revision-30", "saved_revision_id": "revision-31",
            "opening_match_id": "release-w30-opening", "cup_edition_id": "release-w30-cup",
        }
        self.branch = "/admin/runs/test-run/branches/test-branch"
        self.authority = self.branch + "/authoritative-simulation"
        self.tour = self.branch + "/calendar-tour"
        self.history = "/run-containers/test-run/branches/test-branch/saved-revisions"
        self.clock = {"schema_version": "run_calendar.v1", **CALENDAR}
        self.players = ["p1", "p2", "p3", "p4"]
        self.head = "opening"
        self.moments, self.boundaries = [], []
        self.summaries = []
        self.histories = {}
        self.database = root / "acceptance.sqlite"
        self.processes = self.launches()
        self.report = {
            "schema_version": SCHEMA, "tested_sha": SHA, "expected_sha": SHA,
            "status": "passed", "release_approved": False,
            "source_mode": "production_http_sqlite_process",
            "checks": {key: {"status": "passed"} for key in CHECKS},
            "source_before": self.source(), "source_after": self.source(),
            "identities": self.ids, "processes": self.processes,
            "restart_events": [], "moments": self.moments, "boundaries": self.boundaries,
            "artifacts": self.roles, "input": self.write("input.json", FIXTURE),
        }
        self.source_files()
        self.prepare()
        self.journey()
        self.finish()

    @staticmethod
    def source():
        return {"tested_sha": SHA, "tracked_and_untracked_source_clean": True}

    def write(self, name, value):
        raw = json.dumps(value, indent=2, sort_keys=True) + "\n"
        data = raw.encode("utf-8")
        (self.root / name).write_bytes(data)
        return {"path": name, "sha256": hashlib.sha256(data).hexdigest()}

    def role(self, name, value):
        reference = self.write(name + ".json", value)
        self.roles[name] = reference
        return reference

    def read(self, reference):
        return json.loads((self.root / reference["path"]).read_text(encoding="utf-8"))

    def capture(self, body, query, request=None):
        method, path, status, phase = query
        self.counter += 1
        raw = {
            "check": "synthetic-validator-test", "method": method,
            "url": self.processes[phase]["base_url"] + path,
            "request": request, "status_code": status, "response": body,
            "elapsed_seconds": 0.001,
        }
        record = self.write(f"http-{self.counter:04d}.json", raw)
        self.trace.append({
            "process_index": phase, "method": method, "path": path,
            "status": status, "record": record,
        })

    def get(self, name, route, phase=0):
        self.capture(self.read(self.roles[name]), ("GET", route, 200, phase))

    def launches(self):
        rows = []
        epoch = datetime(2030, 1, 1, tzinfo=timezone.utc)
        for index in range(3):
            log = f"process-{index}.log"
            (self.root / log).write_text("Synthetic validator fixture only\n", encoding="utf-8")
            rows.append({
                "index": index, "label": f"process-{index + 1}", "pid": 1000 + index, "port": 8000 + index,
                "base_url": f"http://127.0.0.1:{8000 + index}", "log": log,
                "started_at_utc": (epoch + timedelta(minutes=index * 2)).isoformat(),
                "stopped_at_utc": (epoch + timedelta(minutes=index * 2 + 1)).isoformat(),
                "returncode": 1 if sys.platform == "win32" else 0,
                "platform": sys.platform, "database_path": str(self.database),
                "termination_method": "TerminateProcess" if sys.platform == "win32" else "SIGTERM",
                "wait_succeeded": True,
            })
        return rows

    def source_files(self):
        source = "config/world_packages/official_fax_world"
        entry = {"path": source + "/world.json", "sha256": hashlib.sha256(b"{}").hexdigest(), "bytes": 2}
        manifest = {"schema_version": "prealpha_w30_source_files.v1",
                    "source_directory": source, "files": [entry]}
        for process in self.processes:
            target = self.root / process["label"] / entry["path"]
            target.parent.mkdir(parents=True)
            target.write_bytes(b"{}")
            process["source_files"] = self.write(process["label"] + "-source-files.json", manifest)
        self.roles["source_world_files"] = self.processes[0]["source_files"]

    def week(self, number, season=0):
        return {"calendar": self.clock, "season_index": season, "week": number}

    def view(self, number, *, season=0, native=False):
        result = {
            "schema_version": "calendar_continuation_inspection.v1" if native else "calendar_tour_inspection.v1",
            "run_id": self.ids["run_id"], "branch_id": self.ids["branch_id"],
            "run_calendar": self.clock, "saved": True,
            "saved_head_revision_id": self.head, "draft_version": 1,
            "checkpoint_fingerprint": "checkpoint-" + self.head,
            "tour_fingerprint": "tour-" + self.head,
        }
        if native:
            result["sporting_week"] = self.week(number, season)
        else:
            result["state"] = {"week": self.week(number, season)}
        return result

    def content(self, position=None):
        value = {
            "initial_world": {"fingerprint": "e" * 64, "state": {
                "lifecycle_policy": FIXTURE["lifecycle_policy"],
                "initial_turn_pro": self.turn_pro,
                "players": [{"player_id": player} for player in self.players],
            }},
            "player_lifecycle": self.lifecycle,
        }
        if position:
            season, week = position
            for key in ("calendar_tour_authority", "calendar_player_sporting_checkpoint"):
                value[key] = {"state": {"week": self.week(week, season)}}
        return value

    def revision(self, identity, parent, content):
        payload = {
            "run": {"run_id": self.ids["run_id"]}, "branch": {"branch_id": self.ids["branch_id"]},
            "content": content,
        }
        detail = {
            "run_id": self.ids["run_id"], "branch_id": self.ids["branch_id"],
            "revision_id": identity, "parent_revision_id": parent,
            "content_hash": json_digest(payload), "payload": payload, "is_branch_head": False,
        }
        self.summaries.append({key: detail[key] for key in ("revision_id", "parent_revision_id", "content_hash")})
        return detail

    def prepare(self):
        self.lifecycle = {"states": [{"policy": FIXTURE["lifecycle_policy"]}]}
        self.turn_pro = {
            "schema_version": "initial_turn_pro.v2", "seed": 802,
            "professional_player_ids": self.players, "model": "ownobservation.v1",
        }
        created = {"run_id": self.ids["run_id"], "viewer_branch_id": self.ids["branch_id"],
                   "metadata_json": {"run_calendar": self.clock}}
        self.role("run_created", created)
        self.capture(created, ("POST", "/run-containers", 201, 0), FIXTURE["create_run"])
        self.initial = self.revision("initial", None, {})
        self.role("initial_created", self.initial)
        self.get("initial_created", self.history + "/initial")
        world = {"state": {"entities": [{"source_package_fingerprint": "c" * 64}]},
                 "fingerprint": "d" * 64}
        world_ref = self.role("world_snapshot", world)
        self.get("world_snapshot", self.branch + "/packages")
        adopted = self.revision("adopted", "initial", self.content())
        self.role("adopted_saved", adopted)
        self.adoption_requests(adopted, world["fingerprint"])
        self.get("adopted_saved", self.history + "/adopted")
        configuration = {
            "run_calendar": self.clock, "source_package_fingerprints": ["c" * 64],
            "world_snapshot": world_ref, "source_world_files": self.roles["source_world_files"],
            "lifecycle": self.lifecycle,
            "initial_turn_pro": self.turn_pro, "opening_professional_count": 4,
            "player_ids": self.players, "generation": FIXTURE["generation"],
        }
        self.report["configuration"] = configuration
        self.report["configuration_sha256"] = self.role("configuration", configuration)["sha256"]
        self.matches()

    def adoption_requests(self, saved, package_fingerprint):
        base = "/admin/players/runs/test-run/branches/test-branch/initial-world/calendar-adoption"
        submitted = {
            "generation": FIXTURE["generation"], "lifecycle_policy": FIXTURE["lifecycle_policy"],
            "expected_package_fingerprint": package_fingerprint,
        }
        initial = saved["payload"]["content"]["initial_world"]
        preview = {"initial_world_fingerprint": initial["fingerprint"]}
        self.capture(preview, ("POST", base + "/preview", 200, 0), submitted)
        self.capture(initial, ("POST", base, 201, 0), {
            "review": submitted, "expected_initial_world_fingerprint": initial["fingerprint"],
        })

    def matches(self):
        opponents = [("p1", "p2"), ("p3", "p4"), ("p1", "p3")]
        opening = []
        for index, pair in enumerate(opponents):
            winner, loser = pair
            opening.append({
                "round": ["semifinal_1", "semifinal_2", "final"][index],
                "slot": [1, 1, 2][index],
                "input_context": {
                    "player_a": {"player": {"player_id": winner}},
                    "player_b": {"player": {"player_id": loser}},
                },
                "result": {
                    "match_id": f"opening-{index}", "winner_player_id": winner,
                    "loser_player_id": loser,
                    "rally_log": {"events": [{"rally": i} for i in range(33)]},
                },
            })
        self.played = {"knockout": {"week": self.week(1), "matches": opening}}
        self.role("opening_played", self.played)
        route = self.authority + "/calendar-opening-knockout/simulate"
        self.capture(self.played, ("POST", route, 201, 0),
                     {**FIXTURE["opening"], "entrant_ids": self.players})
        content = self.content()
        content["calendar_standalone_match"] = {"state": self.played["knockout"]}
        self.opening_saved = self.revision("opening", "adopted", content)
        self.role("opening_revision_before", self.opening_saved)
        self.get("opening_revision_before", self.history + "/opening")
        self.cup_matches = [{
            "match_id": "release-w30-cup:" + ["semi-1", "semi-2", "final"][index],
            "player_a_id": pair[0], "player_b_id": pair[1], "winner_player_id": pair[0],
            "rally_count": 33,
        } for index, pair in enumerate(opponents)]
        self.awards = [{"player_id": player, "main_points": points}
                       for player, points in zip(self.players, [100, 30, 60, 30])]

    def observe(self, view):
        number = len(self.moments)
        reference = self.role(f"moment-{number}", view)
        week = view.get("sporting_week", view.get("state", {}).get("week"))
        self.moments.append({"season_index": week["season_index"], "week": week["week"],
                             "inspection": reference})
        return reference

    def boundary(self, index, before):
        phase = 1 if index == 29 else 0
        kind = {0: "sporting_week", 29: "season"}.get(index, "tour_week")
        route = self.authority + "/calendar-sporting-week" if index == 0 else self.tour
        inspect = self.authority + "/calendar-continuation" if index == 0 else self.tour
        before_ref = self.role(f"before-{index}", before)
        self.capture(before, ("GET", inspect, 200, phase))
        command = {
            "expected_saved_head": before["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": before["checkpoint_fingerprint"],
            "expected_tour_fingerprint": before["tour_fingerprint"],
            "seed": 431 if index == 0 else 231,
            "action": "season-transition" if index == 29 else "transition",
        }
        preview = {"preview_fingerprint": f"preview-{index}", "checkpoint_fingerprint": f"result-{index}"}
        self.capture(preview, ("POST", route + "/preview", 200, phase), command)
        request = {"command": command, "expected_preview_fingerprint": preview["preview_fingerprint"],
                   "explicit_confirmation": True}
        endpoint = "/commit" if index == 0 else "/execute"
        self.capture(preview, ("POST", route + endpoint, 201, phase), request)
        previous = self.head
        self.head = f"revision-{index + 2}"
        target = (1, 1) if index == 29 else (0, index + 2)
        after = self.view(target[1], season=target[0], native=index == 0)
        detail = self.revision(self.head, previous, self.content(target))
        self.details[self.head] = detail
        saved = {"saved_revision": {key: detail[key] for key in
                                   ("revision_id", "parent_revision_id", "content_hash")}}
        save_route = self.authority + "/calendar-continuation" if index == 0 else self.tour
        guard = "expected_calendar_sporting_fingerprint" if index == 0 else "expected_calendar_tour_fingerprint"
        value = preview["checkpoint_fingerprint"] if index == 0 else after["tour_fingerprint"]
        self.capture(saved, ("POST", save_route + "/save", 201, phase),
                     {"expected_draft_version": 1, guard: value})
        self.capture(after, ("GET", inspect, 200, phase))
        self.boundaries.append({
            "kind": kind, "before": before_ref,
            "preview": self.role(f"preview-{index}", preview),
            "request": self.role(f"request-{index}", request),
            "receipt": self.role(f"receipt-{index}", preview),
            "save": self.role(f"save-{index}", saved), "after": self.observe(after),
        })
        return after

    def journey(self):
        self.details = {}
        view = self.view(1, native=True)
        self.capture(view, ("GET", self.authority + "/calendar-continuation", 200, 0))
        self.observe(view)
        for index in range(29):
            if index == 1:
                view = self.view(2)
            view = self.boundary(index, view)
            if index == 27:
                cup = deepcopy(view)
                cup["edition_evidence"] = {"release-w30-cup": {
                    "matches": self.cup_matches, "results": self.awards,
                }}
                self.role("cup_inspection", cup)
                self.get("cup_inspection", self.tour)
        self.history_snapshot("w30_", "before", 0)
        self.restart(view, 0)
        self.history_snapshot("w30_", "after", 1)
        view = self.boundary(29, view)
        self.history_snapshot("", "before", 1)
        self.archive("before", 1)
        self.restart(view, 1)
        self.history_snapshot("", "after", 2)
        self.archive("after", 2)
        self.role("opening_revision_after", self.opening_saved)
        self.get("opening_revision_after", self.history + "/opening", 2)
        self.role("w30_saved_final", self.details["revision-30"])
        self.get("w30_saved_final", self.history + "/revision-30", 2)

    def history_snapshot(self, prefix, suffix, phase):
        history = {
            "run_id": self.ids["run_id"], "branch_id": self.ids["branch_id"],
            "saved_head_revision_id": self.head, "has_more_older": False,
            "total_count": len(self.summaries), "saved_revisions": deepcopy(self.summaries),
        }
        values = {
            "history": (history, self.history + "?limit=200"),
            "initial": (self.initial, self.history + "/initial"),
            "saved": (self.details[self.head], self.history + "/" + self.head),
            "opening_replay": ({
                "exact_replay": True, "winner_player_id": "p1", "rally_counts": [33, 33, 33],
            }, self.authority + "/calendar-opening-knockout/release-w30-opening/replay"),
            "cup_replay": ({
                "exact_replay": True, "match_id": "release-w30-cup:final",
                "winner_player_id": "p1", "rally_count": 33,
            }, self.authority + "/calendar-continuation/release-w30-cup:final/replay"),
        }
        if suffix == "before":
            self.histories[prefix] = values
        for role, pair in self.histories[prefix].items():
            body, route = pair
            name = prefix + role + "_" + suffix
            self.role(name, body)
            self.get(name, route, phase)

    def restart(self, view, phase):
        names = ("w30_before", "w30_reopened") if phase == 0 else ("final_before", "final_reopened")
        references = []
        for index, name in enumerate(names):
            references.append(self.role(name, view))
            self.get(name, self.tour, phase + index)
        self.report["restart_events"].append({
            "from_process": phase, "to_process": phase + 1, "previous_terminated": True,
            "database": "acceptance.sqlite", "database_path": str(self.database),
            "before": references[0], "after": references[1],
        })

    def archive(self, suffix, phase):
        summary = {
            "run_id": self.ids["run_id"], "branch_id": self.ids["branch_id"],
            "saved_head_revision_id": self.head,
            "selected": {
                "season_index": 0, "weeks_per_season": 30, "completed_edition_count": 1,
                "editions": [{"edition_id": "release-w30-cup", "week": 29, "champion_player_id": "p1"}],
                "last_week_published_ranking": {
                    "week": 30, "top_players": [
                        {"player_id": row["player_id"], "points": row["main_points"], "rank": i + 1}
                        for i, row in enumerate(self.awards)
                    ],
                },
            },
        }
        name = "season_" + suffix
        self.role(name, summary)
        self.get(name, self.tour + "/seasons/0", phase)

    def finish(self):
        with sqlite3.connect(self.database) as connection:
            connection.execute("CREATE TABLE run_branches (run_id TEXT, branch_id TEXT, saved_head_revision_id TEXT)")
            connection.execute("INSERT INTO run_branches VALUES (?, ?, ?)",
                               ("test-run", "test-branch", self.ids["saved_revision_id"]))
        raw = self.database.read_bytes()
        self.roles["database"] = {"path": "acceptance.sqlite", "sha256": hashlib.sha256(raw).hexdigest()}
        self.persist()

    def persist(self):
        self.role("http_trace", self.trace)
        self.write("result.json", self.report)

    def replace_body(self, reference, transform):
        """Rehash both raw body and matching HTTP records to test semantic guards."""
        original = self.read(reference)
        changed = deepcopy(original)
        transform(changed)
        for entry in self.trace:
            record = self.read(entry["record"])
            if record["response"] == original:
                record["response"] = changed
                entry["record"].update(self.write(entry["record"]["path"], record))
        reference.update(self.write(reference["path"], changed))
        self.persist()

    def replace_roles(self, names, transform):
        for name in names:
            self.replace_body(self.roles[name], transform)

    def edit_capture(self, route, change):
        matches = [row for row in self.trace if row["path"] == route]
        assert len(matches) == 1
        reference = matches[0]["record"]
        record = self.read(reference)
        change(record)
        reference.update(self.write(reference["path"], record))
        self.persist()
