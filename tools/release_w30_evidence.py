"""Verify the bounded W30 HTTP/SQLite journey; never approves a release."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import sqlite3
from urllib.parse import quote

from tools.release_evidence import artifact, json_digest, validate_sha

SCHEMA = "prealpha_w30_evidence.v1"
INPUT_SCHEMA = "prealpha_w30_input.v1"
CHECKS = (
    "setup", "sporting", "all_weeks", "process_restart",
    "season_transition", "explicit_save", "historical_integrity",
)
CALENDAR = {
    "weeks_per_year": 30, "season_start_year_week": 29,
    "start_year": 2030, "season_count": 2,
}
ROLES = {
    "opening_played", "cup_inspection", "w30_before", "w30_reopened",
    "final_before", "final_reopened", "history_before", "history_after",
    "initial_before", "initial_after", "saved_before", "saved_after",
    "season_before", "season_after", "opening_replay_before", "opening_replay_after",
    "cup_replay_before", "cup_replay_after", "http_trace", "database",
    "world_snapshot", "configuration", "initial_created", "run_created", "adopted_saved",
    "opening_revision_before", "opening_revision_after", "w30_saved_final", "source_world_files",
    "w30_history_before", "w30_history_after", "w30_initial_before",
    "w30_initial_after", "w30_saved_before", "w30_saved_after",
    "w30_opening_replay_before", "w30_opening_replay_after",
    "w30_cup_replay_before", "w30_cup_replay_after",
}


def require(condition: object, message: str) -> None:
    if not condition:
        raise ValueError(message)


def object_value(value: object, message: str) -> dict:
    require(isinstance(value, dict), message)
    return value


def list_value(value: object, message: str) -> list:
    require(isinstance(value, list), message)
    return value


def text_value(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def positive_integer(value: object) -> bool:
    return type(value) is int and value > 0


def utc_timestamp(value: object) -> datetime:
    require(isinstance(value, str), "Missing process timestamp")
    parsed = datetime.fromisoformat(value)
    require(parsed.tzinfo is not None, "Process timestamp needs a timezone")
    return parsed


def calendar_value(value: object) -> dict:
    value = object_value(value, "Missing effective Run calendar")
    actual = {key: value.get(key) for key in CALENDAR}
    require(actual == CALENDAR, "W30 fixture calendar differs from the reviewed input")
    return value


def week_value(value: object, expected: tuple[int, int]) -> dict:
    week = object_value(value, "Missing observed sporting week")
    require((week.get("season_index"), week.get("week")) == expected,
            "Observed week is skipped, reordered or closed early")
    calendar_value(week.get("calendar"))
    return week


class W30Evidence:
    def __init__(self, path: Path, expected_sha: str):
        path = path.absolute()
        self.root = path.parent
        artifact(self.root, path)
        self.report = object_value(json.loads(path.read_text(encoding="utf-8")),
                                   "W30 report is not an object")
        self.expected_sha = expected_sha
        self.files: dict[str, dict] = {}
        self.identities: dict = {}
        self.fixture: dict = {}

    def reference(self, value: object) -> dict:
        value = object_value(value, "Missing W30 artifact reference")
        require(text_value(value.get("path")), "W30 artifact omits its path")
        actual = artifact(self.root, Path(value["path"]))
        require(actual["sha256"] == value.get("sha256"), "W30 artifact bytes changed")
        if "bytes" in value:
            require(actual["bytes"] == value["bytes"], "W30 artifact length changed")
        return actual

    def read(self, reference: object) -> object:
        path = self.root / self.reference(reference)["path"]
        return json.loads(path.read_text(encoding="utf-8"))

    def role(self, name: str) -> dict:
        return object_value(self.read(self.files[name]), "Malformed W30 role: " + name)

    def owned(self, value: object) -> dict:
        value = object_value(value, "Missing Run/Branch evidence")
        require((value.get("run_id"), value.get("branch_id"))
                == (self.identities["run_id"], self.identities["branch_id"]),
                "Evidence belongs to another Run/Branch")
        return value

    def validate(self) -> dict:
        self.envelope()
        self.inputs()
        self.files = object_value(self.report.get("artifacts"), "Missing W30 artifacts")
        require(ROLES <= self.files.keys(), "W30 evidence omits required artifact roles")
        for reference in self.files.values():
            self.reference(reference)
        self.processes()
        self.source_files()
        self.trace = W30Traffic(self)
        self.setup()
        self.moments()
        self.boundaries()
        self.sporting()
        self.restarts()
        self.history()
        self.season()
        self.database()
        return self.report

    def envelope(self) -> None:
        require(self.report.get("schema_version") == SCHEMA, "Wrong W30 evidence schema")
        validate_sha(self.expected_sha, self.report.get("tested_sha"))
        require(self.report.get("expected_sha") == self.expected_sha, "W30 expected SHA changed")
        require(self.report.get("status") == "passed", "W30 journey did not complete")
        require(self.report.get("release_approved") is False, "W30 cannot approve release")
        require(self.report.get("source_mode") == "production_http_sqlite_process",
                "W30 requires the production HTTP/SQLite process")
        for key in ("source_before", "source_after"):
            source = object_value(self.report.get(key), "Missing source check")
            validate_sha(self.expected_sha, source.get("tested_sha"))
            require(source.get("tracked_and_untracked_source_clean") is True,
                    "W30 checkout was not clean throughout execution")
        checks = object_value(self.report.get("checks"), "Missing W30 stages")
        require(set(checks) == set(CHECKS), "Wrong W30 stage inventory")
        for key in CHECKS:
            stage = object_value(checks[key], "Malformed W30 stage")
            require(stage.get("status") == "passed", "W30 stage did not pass: " + key)

    def inputs(self) -> None:
        from tools.release_w30_setup import FIXTURE

        self.fixture = object_value(self.read(self.report.get("input")), "Missing W30 input")
        require(self.fixture == FIXTURE, "W30 input differs from the reviewed fixture")
        require(self.fixture.get("schema_version") == INPUT_SCHEMA, "Wrong W30 input schema")
        require(self.fixture.get("fixture_id") == "synthetic_four_player_w30.v1",
                "Wrong reviewed W30 fixture")
        creation = object_value(self.fixture.get("create_run"), "Missing Run creation input")
        calendar_value(creation.get("calendar"))
        configuration = object_value(self.report.get("configuration"), "Missing W30 configuration")
        calendar_value(configuration.get("run_calendar"))

        self.identities = object_value(self.report.get("identities"), "Missing W30 identities")
        for key in ("run_id", "branch_id", "initial_revision_id", "opening_revision_id",
                    "w30_revision_id", "saved_revision_id", "opening_match_id", "cup_edition_id"):
            require(text_value(self.identities.get(key)), "Missing W30 identity: " + key)
        run, branch = (quote(self.identities[key], safe="") for key in ("run_id", "branch_id"))
        self.branch = f"/admin/runs/{run}/branches/{branch}"
        self.authority = self.branch + "/authoritative-simulation"
        self.tour = self.branch + "/calendar-tour"
        self.history_path = f"/run-containers/{run}/branches/{branch}/saved-revisions"

    def processes(self) -> None:
        self.launches = list_value(self.report.get("processes"), "Missing actual OS processes")
        require(len(self.launches) == 3, "W30 requires three separate OS processes")
        pids = []
        last_stop = None
        database_path = None
        for index, value in enumerate(self.launches):
            process = object_value(value, "Malformed process evidence")
            require(process.get("index") == index, "Process order differs")
            require(positive_integer(process.get("pid")), "Missing actual process PID")
            pids.append(process["pid"])
            require(positive_integer(process.get("port")), "Missing process port")
            require(process.get("base_url") == f"http://127.0.0.1:{process['port']}",
                    "Unexpected process origin")
            start = utc_timestamp(process.get("started_at_utc"))
            stop = utc_timestamp(process.get("stopped_at_utc"))
            require(stop >= start, "Process stop predates its start")
            self.stopped_process(process)
            if database_path is None:
                database_path = process["database_path"]
            require(process["database_path"] == database_path, "Processes use different SQLite inputs")
            if last_stop is not None:
                require(start >= last_stop, "Restart began before the old process stopped")
            last_stop = stop
            log = artifact(self.root, Path(process["log"]))
            if "log_sha256" in process:
                require(log["sha256"] == process["log_sha256"], "Process log changed")
        require(len(set(pids)) == 3, "The same OS process cannot prove three launches")

    @staticmethod
    def stopped_process(process: dict) -> None:
        require(type(process.get("returncode")) is int, "Process termination is unproved")
        require(process.get("wait_succeeded") is True, "Process termination did not complete")
        platform = process.get("platform")
        require(text_value(platform), "Missing tested process platform")
        method = "TerminateProcess" if platform == "win32" else "SIGTERM"
        require(process.get("termination_method") == method, "Missing intended process termination")
        path = process.get("database_path")
        require(text_value(path), "Process omits physical SQLite path")
        parsed = PureWindowsPath(path) if platform == "win32" else PurePosixPath(path)
        require(parsed.is_absolute(), "Process SQLite identity must be absolute")

    def source_files(self) -> None:
        manifest = self.role("source_world_files")
        require(manifest.get("schema_version") == "prealpha_w30_source_files.v1",
                "Missing copied source-file manifest")
        directory = "config/world_packages/official_fax_world"
        require(manifest.get("source_directory") == directory, "Copied another source World")
        entries = list_value(manifest.get("files"), "Missing immutable source files")
        require(bool(entries), "Source World copy is empty")
        paths = [entry.get("path") for entry in entries]
        require(len(paths) == len(set(paths)), "Source manifest repeats a file")
        require(self.report["configuration"].get("source_world_files") == self.files["source_world_files"],
                "Configuration omits the retained source input")
        for process in self.launches:
            require(self.read(process.get("source_files")) == manifest, "Processes use different source files")
            for entry in entries:
                self.source_file(process, object_value(entry, "Malformed source file"), directory)

    def source_file(self, process: dict, entry: dict, directory: str) -> None:
        path = entry.get("path")
        require(isinstance(path, str) and path.startswith(directory + "/"), "Foreign source file path")
        label = process.get("label")
        require(text_value(label), "Process omits isolated source directory")
        actual = artifact(self.root, Path(label) / path)
        require((actual["sha256"], actual["bytes"]) == (entry.get("sha256"), entry.get("bytes")),
                "Copied source file changed")

    def setup(self) -> None:
        require(self.role("configuration") == self.report["configuration"],
                "Configuration artifact differs from report")
        require(self.report.get("configuration_sha256") == self.files["configuration"]["sha256"],
                "W30 effective configuration changed")
        created = self.role("run_created")
        require((created.get("run_id"), created.get("viewer_branch_id"))
                == (self.identities["run_id"], self.identities["branch_id"]),
                "Created Run differs from observed identity")
        metadata = object_value(created.get("metadata_json"), "Created Run omits effective calendar")
        calendar_value(metadata.get("run_calendar"))
        capture = self.trace.find(created, ("POST", "/run-containers", 201, 0))
        require(capture["request"] == self.fixture["create_run"], "Run creation input changed")
        world = self.role("world_snapshot")
        self.trace.find(world, ("GET", self.branch + "/packages", 200, 0))
        state = object_value(world.get("state"), "Missing copied World state")
        entities = list_value(state.get("entities"), "Missing copied World entities")
        fingerprints = sorted({entity["source_package_fingerprint"] for entity in entities})
        require(bool(fingerprints), "Copied World has no source provenance")
        require(sorted(self.report["configuration"].get("source_package_fingerprints", []))
                == fingerprints, "Copied World provenance differs from configuration")

    def inspection(self, value: object, position: tuple[int, int]) -> dict:
        view = self.owned(value)
        calendar_value(view.get("run_calendar"))
        require(view.get("saved") is True, "Observed week was not explicitly Saved")
        schema = view.get("schema_version")
        if schema == "calendar_continuation_inspection.v1":
            observed = view.get("sporting_week")
        else:
            require(schema == "calendar_tour_inspection.v1", "Unexpected W30 inspection schema")
            observed = object_value(view.get("state"), "Missing Tour state").get("week")
        week_value(observed, position)
        require(text_value(view.get("saved_head_revision_id")), "Inspection omits Saved HEAD")
        return view

    def inspection_path(self, view: dict) -> str:
        if view["schema_version"] == "calendar_continuation_inspection.v1":
            return self.authority + "/calendar-continuation"
        return self.tour

    def moments(self) -> None:
        self.visited = list_value(self.report.get("moments"), "Missing observed weeks")
        require(len(self.visited) == 31, "All 30 weeks and Season 2 Week 1 must be observed")
        last = -1
        for index, item in enumerate(self.visited):
            moment = object_value(item, "Malformed observed week")
            position = (0, index + 1) if index < 30 else (1, 1)
            require((moment.get("season_index"), moment.get("week")) == position,
                    "Claimed weeks are skipped or out of order")
            view = self.inspection(self.read(moment.get("inspection")), position)
            phase = 0 if index < 30 else 1
            query = ("GET", self.inspection_path(view), 200, phase)
            capture = self.trace.find(view, query, last)
            last = capture["index"]

    def boundaries(self) -> None:
        boundaries = list_value(self.report.get("boundaries"), "Missing actual transitions")
        require(len(boundaries) == 30, "Missing one or more of the 30 transitions")
        last = -1
        self.saved_ids = []
        for index, boundary in enumerate(boundaries):
            validator = W30Boundary(self, object_value(boundary, "Malformed boundary"), index)
            last, revision = validator.validate(last)
            self.saved_ids.append(revision)

    def sporting(self) -> None:
        from tools.release_w30_checks import W30Sporting

        W30Sporting(self).validate()

    def restarts(self) -> None:
        events = list_value(self.report.get("restart_events"), "Missing restart evidence")
        require(len(events) == 2, "Both W30 and S2W1 must be cold-reopened")
        for index, roles in enumerate((("w30_before", "w30_reopened"), ("final_before", "final_reopened"))):
            event = object_value(events[index], "Malformed restart evidence")
            require((event.get("from_process"), event.get("to_process")) == (index, index + 1),
                    "Restart uses the wrong OS process")
            require(event.get("previous_terminated") is True, "Previous process is not terminated")
            require(event.get("database") == self.reference(self.files["database"])["path"],
                    "Restart uses another SQLite input")
            require(event.get("database_path") == self.launches[index]["database_path"],
                    "Restart physical SQLite identity changed")
            before, after = (self.role(role) for role in roles)
            require(before == after, "Cold Inspect changed the Saved state")
            require(self.read(event.get("before")) == before, "Restart before-state differs")
            require(self.read(event.get("after")) == after, "Restart reopened-state differs")
            self.trace.find(before, ("GET", self.tour, 200, index))
            self.trace.find(after, ("GET", self.tour, 200, index + 1))
            self.inspection(after, (0, 30) if index == 0 else (1, 1))

    def history(self) -> None:
        from tools.release_w30_checks import W30History

        W30History(self).validate()

    def season(self) -> None:
        before, after = self.role("season_before"), self.role("season_after")
        require(before == after, "Restart changed the closed season archive")
        self.owned(after)
        require(after.get("saved_head_revision_id") == self.identities["saved_revision_id"],
                "Closed season is read from another Saved HEAD")
        selected = object_value(after.get("selected"), "Missing authenticated closed season")
        require((selected.get("season_index"), selected.get("weeks_per_season")) == (0, 30),
                "Season closed on a different clock")
        require(selected.get("completed_edition_count") == 1, "Late cup did not complete exactly once")
        editions = list_value(selected.get("editions"), "Missing signed Editions")
        require(len(editions) == 1, "Signed Edition list differs")
        cup = object_value(editions[0], "Malformed signed cup")
        require((cup.get("edition_id"), cup.get("week")) == (self.identities["cup_edition_id"], 29),
                "Signed season contains a different or early Edition")
        ranking = object_value(selected.get("last_week_published_ranking"), "Missing final-week ranking")
        require(ranking.get("week") == 30, "Week 30 ranking was not published")
        rows = list_value(ranking.get("top_players"), "Missing actual published ranking players")
        require(len(rows) == 4, "Final published ranking omits fixture players")
        require({row.get("player_id"): row.get("points") for row in rows} == self.cup_awards,
                "Published ranking differs from the signed cup awards")
        require(cup.get("champion_player_id") == self.cup_winner, "Signed season changed actual champion")
        self.trace.find(before, ("GET", self.tour + "/seasons/0", 200, 1))
        self.trace.find(after, ("GET", self.tour + "/seasons/0", 200, 2))

    def database(self) -> None:
        path = self.root / self.reference(self.files["database"])["path"]
        connection = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        try:
            require(connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)],
                    "Retained SQLite failed integrity_check")
            row = connection.execute(
                "SELECT saved_head_revision_id FROM run_branches WHERE run_id=? AND branch_id=?",
                (self.identities["run_id"], self.identities["branch_id"]),
            ).fetchone()
            require(row == (self.identities["saved_revision_id"],), "Retained SQLite belongs to another HEAD")
        finally:
            connection.close()


class W30Traffic:
    def __init__(self, evidence: W30Evidence):
        self.evidence = evidence
        trace = list_value(evidence.read(evidence.files["http_trace"]), "Missing HTTP trace")
        require(bool(trace), "Empty HTTP trace")
        self.index: dict[tuple, list] = defaultdict(list)
        self.routes: dict[tuple, list] = defaultdict(list)
        self.previous_phase = 0
        for index, item in enumerate(trace):
            self.add(index, object_value(item, "Malformed HTTP trace entry"))

    def add(self, index: int, entry: dict) -> None:
        phase = entry.get("process_index")
        require(type(phase) is int and 0 <= phase < 3, "HTTP trace uses an unknown process")
        require(phase >= self.previous_phase, "HTTP traffic returned to a terminated process")
        self.previous_phase = phase
        raw = object_value(self.evidence.read(entry.get("record")), "Missing raw HTTP record")
        require((raw.get("method"), raw.get("status_code")) == (entry.get("method"), entry.get("status")),
                "HTTP trace differs from its raw response")
        require(raw.get("url") == self.evidence.launches[phase]["base_url"] + entry["path"],
                "HTTP capture has a foreign process origin or route")
        require(entry.get("status") in {200, 201}, "Failed HTTP cannot supply a passing W30 journey")
        require("error" not in raw, "HTTP capture records a request error")
        key = (entry["method"], entry["path"], entry["status"], phase, json_digest(raw.get("response")))
        record = {**raw, "index": index}
        self.index[key].append(record)
        self.routes[key[:4]].append(record)

    def one(self, query: tuple) -> dict:
        records = self.routes.get(query, [])
        require(len(records) == 1, "Expected exactly one raw HTTP operation: " + query[1])
        return records[0]

    def find(self, body: object, query: tuple, after: int = -1) -> dict:
        for record in self.index.get((*query, json_digest(body)), []):
            if record["index"] >= after:
                return record
        raise ValueError("Missing or out-of-order raw HTTP evidence: " + query[1])


class W30Boundary:
    def __init__(self, evidence: W30Evidence, boundary: dict, index: int):
        self.e = evidence
        self.row = boundary
        self.index = index
        self.phase = 1 if index == 29 else 0
        self.position = (0, index + 1)
        self.target = (1, 1) if index == 29 else (0, index + 2)

    def validate(self, after: int) -> tuple[int, str]:
        expected_kind = {0: "sporting_week", 29: "season"}.get(self.index, "tour_week")
        require(self.row.get("kind") == expected_kind, "Wrong transition type or early season closure")
        before = self.e.inspection(self.e.read(self.row.get("before")), self.position)
        next_view = self.e.inspection(self.e.read(self.row.get("after")), self.target)
        require(next_view == self.e.read(self.e.visited[self.index + 1]["inspection"]),
                "Transition does not reach the observed next week")
        first = self.e.trace.find(before, ("GET", self.e.inspection_path(before), 200, self.phase), after)
        route = self.e.authority + "/calendar-sporting-week" if self.index == 0 else self.e.tour
        preview = object_value(self.e.read(self.row.get("preview")), "Missing transition preview")
        request = object_value(self.e.read(self.row.get("request")), "Missing confirmed transition request")
        command = object_value(request.get("command"), "Missing transition command")
        self.command(command, before)
        pre = self.e.trace.find(preview, ("POST", route + "/preview", 200, self.phase), first["index"])
        require(pre.get("request") == command, "Transition command differs from its preview")
        require(request.get("explicit_confirmation") is True, "Transition lacks explicit confirmation")
        require(request.get("expected_preview_fingerprint") == preview.get("preview_fingerprint"),
                "Transition confirmation differs from reviewed preview")
        require(text_value(preview.get("preview_fingerprint")), "Missing preview fingerprint")
        endpoint = "/commit" if self.index == 0 else "/execute"
        receipt = object_value(self.e.read(self.row.get("receipt")), "Missing executed transition")
        commit = self.e.trace.find(receipt, ("POST", route + endpoint, 201, self.phase), pre["index"] + 1)
        require(commit.get("request") == request, "Executed transition differs from reviewed request")
        return self.save(before, next_view, receipt, commit["index"])

    def command(self, command: dict, before: dict) -> None:
        require(command.get("expected_saved_head") == before["saved_head_revision_id"],
                "Transition starts from another Saved HEAD")
        require(command.get("expected_checkpoint_fingerprint") == before.get("checkpoint_fingerprint"),
                "Transition starts from another sporting checkpoint")
        seed = self.e.fixture["sporting_week_seed"] if self.index == 0 else self.e.fixture["tour_seed"]
        require(command.get("seed") == seed, "Transition seed differs from input")
        if self.index:
            require(command.get("action") == ("season-transition" if self.index == 29 else "transition"),
                    "A different operation cannot stand in for a week transition")
            require(command.get("expected_tour_fingerprint") == before.get("tour_fingerprint"),
                    "Transition starts from another Tour")

    def save(self, before: dict, after: dict, receipt: dict, last: int) -> tuple[int, str]:
        saved = object_value(self.e.read(self.row.get("save")), "Missing explicit Save receipt")
        revision = object_value(saved.get("saved_revision"), "Missing Saved revision")
        require(revision.get("parent_revision_id") == before["saved_head_revision_id"],
                "Save does not descend from the transition source")
        require(revision.get("revision_id") == after["saved_head_revision_id"],
                "Observed week is not the explicitly Saved revision")
        require(revision.get("revision_id") != before["saved_head_revision_id"], "Save did not create a revision")
        route = self.e.authority + "/calendar-continuation" if self.index == 0 else self.e.tour
        capture = self.e.trace.find(saved, ("POST", route + "/save", 201, self.phase), last + 1)
        request = object_value(capture.get("request"), "Missing Save command")
        require(type(request.get("expected_draft_version")) is int, "Save omits draft concurrency guard")
        if self.index == 0:
            require(request.get("expected_calendar_sporting_fingerprint") == receipt.get("checkpoint_fingerprint"),
                    "Save refers to a different sporting result")
        else:
            require(request.get("expected_calendar_tour_fingerprint") == after.get("tour_fingerprint"),
                    "Save refers to a different Tour result")
        final = self.e.trace.find(after, ("GET", self.e.inspection_path(after), 200, self.phase), capture["index"] + 1)
        return final["index"], revision["revision_id"]


def validate_w30_report(path: Path, expected_sha: str) -> dict:
    """Return one verified W30 result; it is never release authorization."""
    return W30Evidence(path, expected_sha).validate()
