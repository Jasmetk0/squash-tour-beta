"""Exact evidence contract for a disposable incompatible Calendar import diagnostic."""
from __future__ import annotations

from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import re
import shutil
import sqlite3
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.season_calendar_service import SeasonCalendar, SeasonCalendarRegistry, SeasonCalendarService
from beta_engine.application.tournament_templates_service import TournamentTemplatesConfigService
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import PackagePreview, RunPackageState, canonical_hash
from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.domain.tournaments.models import SeasonCalendarEvent, SeasonCalendarMetadata
from beta_engine.infrastructure.db.run_package_state import load_saved_run_package_state
from tools.release_calendar_checks import checked_artifact, mapping, require, seconds, sequence, timestamp
from tools.release_evidence import ROOT, sha256_file, source_identity, validate_sha

SCHEMA = "prealpha_calendar_import_diagnostic.v1"
TARGET = RunCalendar(52, 1, 2000, 2)
PACKAGE = "calendar-2000-2001"
CASES = ("full_unresolved", "exclude_week58")
SOURCE_FILES = (
    "tools/probe_calendar_import_gap.py",
    "tools/release_calendar_import_diagnostic.py",
    "tools/release_evidence.py",
    "tools/release_calendar_checks.py",
    "tests/api/test_saved_revision_history_api.py",
    "src/beta_engine/application/season_calendar_service.py",
    "src/beta_engine/application/calendar_package_run_adapter.py",
    "src/beta_engine/application/run_package_service.py",
    "src/beta_engine/domain/run_packages.py",
    "src/beta_engine/domain/run_revisions.py",
    "src/beta_engine/domain/tournaments/models.py",
    "src/beta_engine/domain/calendar/run_calendar.py",
    "src/beta_engine/infrastructure/db/run_package_state.py",
    "src/beta_engine/api/routers/admin_run_packages.py",
)
ROW_FIELDS = (
    "revision_id", "run_id", "branch_id", "sequence", "parent_revision_id",
    "kind", "payload_schema_version", "payload_json", "change_summary_json", "content_hash",
)
CONFIGURATION = {
    "source": "synthetic_W61_offset1_not_reference_FAX",
    "target_calendar": TARGET.to_metadata(),
    "source_weeks": [10, 58],
    "cases": list(CASES),
    "restart": "new_application_and_thread_SQLite_reopen_not_OS_process",
    "scope": "Master 6.11 generic source Calendar import diagnostic; no sporting play",
}


def source_registry() -> SeasonCalendarRegistry:
    events = [
        SeasonCalendarEvent(
            event_id=f"probe-w{week}", template_id="calendar-import-probe",
            event_name=f"Synthetic import W{week}", season="2000/2001",
            season_week=week, start_season_week=week, end_season_week=week,
            calendar_year=2000, year_week=week, host_country="CZE", region="Europe",
            main_draw_size=2, ranking_status="unranked", ranking_configuration_legacy=False,
        )
        for week in (10, 58)
    ]
    metadata = SeasonCalendarMetadata(
        season="2000/2001", season_start_calendar_year=2000,
        season_start_year_week=1, total_season_weeks=61, event_count=2,
        build_fingerprint=canonical_hash([event.model_dump(mode="json") for event in events]),
        dry_run=False,
    )
    return SeasonCalendarRegistry(calendars_by_season={
        "2000/2001": SeasonCalendar(season="2000/2001", events=events, metadata=metadata),
    })


def expected_input_bytes() -> bytes:
    return (json.dumps(source_registry().model_dump(mode="json"), sort_keys=True,
                       indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def validate_source_input(path: Path, digests: tuple[str, str]) -> None:
    require(path.read_bytes() == expected_input_bytes(), "Disposable source fixture differs")
    actual = sha256_file(path)
    require(digests == (actual, actual), "Disposable source changed")


def source_document(path: Path):
    service = SeasonCalendarService(
        TournamentTemplatesConfigService(), calendar_registry_path=path,
    )
    return CalendarPackageRunAdapter(service).build_document("2000/2001")


def confirm_request(preview: dict, case: str) -> dict:
    require(case in CASES, "Unknown import case")
    return {
        "command_id": case + "-confirm",
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "conflict_resolutions": {},
        "selected_entities": None if case == "full_unresolved" else [
            PACKAGE + "/calendar.metadata", PACKAGE + "/probe-w10",
        ],
    }


def read_signed_rows(database: Path, scope: tuple[str, str]) -> list[dict]:
    with closing(sqlite3.connect(database.absolute().as_uri() + "?mode=ro", uri=True)) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT " + ", ".join(ROW_FIELDS) + " FROM branch_saved_revisions "
            "WHERE run_id = ? AND branch_id = ? ORDER BY sequence, revision_id", scope,
        )
        return [dict(row) for row in rows]



def read_evidence_signed_rows(root: Path, database: dict, manifest: dict,
                              scope: tuple[str, str]) -> list[dict]:
    main = checked_artifact(root, database)
    require(manifest.get(main["path"]) == main, "SQLite database is absent from manifest")
    references = [main]
    for suffix in ("-wal", "-shm"):
        name = main["path"] + suffix
        if name in manifest:
            reference = checked_artifact(root, manifest[name])
            require(reference["path"] == name, "SQLite companion path differs")
            references.append(reference)
        else:
            original = root / name
            require(not original.exists() and not original.is_symlink(),
                    "Unmanifested SQLite companion")
    try:
        with TemporaryDirectory(prefix="calendar-import-sqlite-") as directory:
            destination = Path(directory)
            for reference in references:
                shutil.copyfile(root / reference["path"], destination / Path(reference["path"]).name)
            return read_signed_rows(destination / Path(main["path"]).name, scope)
    finally:
        for reference in references:
            checked_artifact(root, reference)


def verified_payload(row: dict, scope: tuple[str, str]) -> dict:
    require(set(row) == set(ROW_FIELDS), "Saved row shape differs")
    require((row["run_id"], row["branch_id"]) == scope, "Foreign Saved row")
    require(type(row["sequence"]) is int and row["sequence"] > 0, "Invalid Saved sequence")
    payload = mapping(json.loads(row["payload_json"]), "Invalid Saved payload")
    summary = mapping(json.loads(row["change_summary_json"]), "Invalid Saved summary")
    require((payload["run"]["run_id"], payload["branch"]["branch_id"]) == scope,
            "Saved payload scope differs")
    arguments = {key: row[key] for key in ROW_FIELDS[:6]}
    digest = saved_revision_content_hash(**arguments, payload_schema_version=row["payload_schema_version"],
                                         payload=payload, change_summary=summary)
    require(digest == row["content_hash"], "Saved content hash differs")
    return payload


def verified_rows(rows: object, scope: tuple[str, str]) -> list[dict]:
    rows = sequence(rows, "Missing Saved rows")
    require(bool(rows), "Empty Saved lineage")
    identities = [mapping(row, "Invalid Saved row")["revision_id"] for row in rows]
    require(len(identities) == len(set(identities)), "Duplicate Saved identity")
    require([row["sequence"] for row in rows] == list(range(1, len(rows) + 1)),
            "Saved sequence is not complete and ordered")
    for row in rows:
        verified_payload(row, scope)
    return rows


def saved_calendar(snapshot: dict, scope: tuple[str, str]) -> dict:
    rows = verified_rows(snapshot["saved_rows"], scope)
    state = load_saved_run_package_state(verified_payload(rows[-1], scope),
                                         run_id=scope[0], branch_id=scope[1])
    require(state is not None, "Successful Save lacks the Package component")
    projection = CalendarPackageRunAdapter.project_calendar(state, package_id=PACKAGE)
    events = {event.event_id: event.season_week for event in projection.calendar.events}
    require(bool(events), "Saved Calendar has no events")
    return {
        "revision_id": rows[-1]["revision_id"], "content_hash": rows[-1]["content_hash"],
        "package_fingerprint": state.fingerprint, "events": events,
        "outside_target": sorted(key for key, week in events.items() if week > TARGET.weeks_per_year),
    }


def require_preserved(before: dict, after: dict) -> None:
    old = {row["revision_id"]: row for row in before["saved_rows"]}
    new = {row["revision_id"]: row for row in after["saved_rows"]}
    require(all(new.get(identity) == row for identity, row in old.items()),
            "Previously Saved rows changed")


def require_loopback_origin(value: object) -> None:
    require(isinstance(value, str), "HTTP origin is not a string")
    parsed = urlsplit(value)
    port = parsed.port
    require(port is not None and 1 <= port <= 65535, "Invalid loopback HTTP port")
    expected = ("http", "127.0.0.1:" + str(port), "", "", "")
    require(parsed == expected and parsed.geturl() == value,
            "HTTP origin is not canonical loopback")


class CapturedCase:
    def __init__(self, case: str, capture: dict):
        require(case in CASES, "Unknown import case")
        self.case, self.capture = case, capture
        self.http = sequence(capture["http"], "Missing HTTP transcript")
        self.records = {mapping(row, "Malformed HTTP record")["id"]: row for row in self.http}
        require(len(self.records) == len(self.http), "Duplicate HTTP record")
        self.used: list[str] = []
        self.times = []
        self.observed = {"case_id": case, "confirm_status": None, "save_status": None,
                         "reopen_performed": False, "canon_violation_reproduced": False}

    def request(self, label: str, specification: tuple) -> tuple[int, dict]:
        method, path, body, allowed = specification
        record = self.records[label]
        require(record["method"] == method and record["path"] == path
                and record["request"] == body, "HTTP command differs")
        require(type(record["status"]) is int and record["status"] in allowed,
                "Unexpected HTTP status")
        instance = 2 if label.startswith("reopened:") else 1
        require(record["application_instance"] == instance, "Wrong application instance")
        require_loopback_origin(record["base_url"])
        started, finished = timestamp(record["started_at_utc"]), timestamp(record["finished_at_utc"])
        require(started <= finished, "HTTP timestamps reversed")
        seconds(record["elapsed_seconds"], "Invalid HTTP duration")
        self.times.append((started, finished))
        self.used.append(label)
        return record["status"], mapping(record["response"], "Invalid HTTP response")

    def snapshot(self, phase: str) -> dict:
        value = mapping(self.capture["snapshots"][phase], "Missing snapshot")
        paths = {
            "run": self.run_path, "draft": self.branch_path + "/working-draft",
            "history": self.branch_path + "/saved-revisions", "packages": self.packages,
        }
        require(set(value) == {*paths, "saved_rows"}, "Snapshot shape differs")
        for key, path in paths.items():
            _, observed = self.request(phase + ":" + key, ("GET", path, None, {200}))
            require(value[key] == observed, "Snapshot differs from HTTP response")
        require(value["run"]["run_id"] == self.scope[0], "Foreign Run snapshot")
        require(value["run"]["viewer_branch_id"] == self.scope[1], "Viewer selection changed")
        require(RunCalendar.from_metadata(value["run"]["metadata_json"]["run_calendar"]) == TARGET,
                "Target Run calendar changed")
        for key in ("draft", "history"):
            require((value[key]["run_id"], value[key]["branch_id"]) == self.scope,
                    "Foreign Branch snapshot")
        rows = verified_rows(value["saved_rows"], self.scope)
        require(value["history"]["saved_head_revision_id"] == rows[-1]["revision_id"],
                "History HEAD differs from retained SQLite")
        require([row["revision_id"] for row in value["history"]["saved_revisions"]]
                == [row["revision_id"] for row in rows], "HTTP lineage differs")
        return value

    def begin(self) -> dict:
        request = {"display_name": self.case, "calendar": {
            key: value for key, value in TARGET.to_metadata().items() if key != "schema_version"
        }}
        _, created = self.request("create", ("POST", "/run-containers", request, {201}))
        self.scope = (created["run_id"], created["viewer_branch_id"])
        require(all(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", value)
                    for value in self.scope), "Invalid created identity")
        self.run_path = "/run-containers/" + self.scope[0]
        self.branch_path = self.run_path + "/branches/" + self.scope[1]
        self.packages = "/admin/runs/" + self.scope[0] + "/branches/" + self.scope[1] + "/packages"
        self.source_path = self.packages + "/source-calendar/2000-2001"
        return self.snapshot("before")

    def preview(self, before: dict) -> dict | None:
        status, preview = self.request("preview", ("POST", self.source_path + "/preview", None, {200, 409}))
        self.observed["preview_status"] = status
        require(self.snapshot("after_preview") == before, "Preview mutated authoritative state")
        self.final = before
        if status == 409:
            self.observed["behavior"] = "preview_rejected"
            return None
        parsed = PackagePreview.model_validate({key: value for key, value in preview.items()
                                               if key != "preview_fingerprint"})
        require(parsed.preview_fingerprint == preview["preview_fingerprint"], "Preview fingerprint differs")
        require(parsed.document.model_dump(mode="json") == self.capture["source_document"],
                "Preview source differs from the disposable input")
        require((parsed.run_id, parsed.branch_id) == self.scope, "Preview target differs")
        return preview

    def confirm(self, preview: dict, before: dict) -> dict | None:
        status, applied = self.request("confirm", (
            "POST", self.source_path + "/confirm", confirm_request(preview, self.case), {200, 409},
        ))
        self.observed["confirm_status"] = status
        self.final = self.snapshot("after_confirm")
        require_preserved(before, self.final)
        if status == 409:
            require(self.final == before, "Rejected confirmation mutated state")
            self.observed["behavior"] = "confirmation_rejected"
            return None
        state = RunPackageState.model_validate(applied["state"])
        require((state.run_id, state.branch_id) == self.scope, "Applied Package scope differs")
        require(state.fingerprint == applied["state_fingerprint"], "Applied fingerprint differs")
        require(self.final["packages"] == {"state": applied["state"], "fingerprint": state.fingerprint},
                "Applied response differs from live Package state")
        return applied

    def save(self, applied: dict) -> None:
        prior = self.final
        status, response = self.request("explicit_save", (
            "POST", self.branch_path + "/working-draft/save",
            {"expected_draft_version": applied["draft_version"]}, {201, 409},
        ))
        self.observed["save_status"] = status
        self.final = self.snapshot("after_save")
        require_preserved(prior, self.final)
        if status == 409:
            require(self.final == prior, "Rejected Save mutated state")
            self.observed["behavior"] = "confirmation_accepted_save_rejected"
            return
        saved = saved_calendar(self.final, self.scope)
        require(response["saved_revision"]["revision_id"] == saved["revision_id"], "Save HEAD differs")
        require(saved["package_fingerprint"] == applied["state_fingerprint"], "Save changed Package state")
        reopened = self.snapshot("reopened")
        require(reopened == self.final, "Application reopen changed observed state")
        self.final = reopened
        self.observed.update(saved=saved, reopen_performed=True, behavior="selected_calendar_saved")
        expected = {"probe-w10": 10, "probe-w58": 58} if self.case == "full_unresolved" else {"probe-w10": 10}
        require(saved["events"] == expected, "Saved Calendar differs from explicitly selected source scope")
        if self.case == "full_unresolved":
            self.observed["canon_violation_reproduced"] = "probe-w58" in saved["outside_target"]
            if self.observed["canon_violation_reproduced"]:
                self.observed["behavior"] = "unresolved_week58_saved_in_w52"

    def validate(self) -> dict:
        before = self.begin()
        preview = self.preview(before)
        if preview is not None:
            applied = self.confirm(preview, before)
            if applied is not None:
                self.save(applied)
        require(self.used == [row["id"] for row in self.http], "HTTP transcript is incomplete or has extra calls")
        require(set(self.capture["snapshots"]) == {label.split(":")[0] for label in self.used if ":" in label},
                "Snapshot inventory differs")
        require(all(one[1] <= two[0] for one, two in zip(self.times, self.times[1:])),
                "HTTP chronology differs")
        return {**self.observed, "run_id": self.scope[0], "branch_id": self.scope[1],
                "original_saved_rows_unchanged": True, "source_input_unchanged": True,
                "release_approved": False}


def acceptance_status(observations: dict) -> str:
    require(set(observations) == set(CASES), "Missing diagnostic case")
    return "failed" if any(row["canon_violation_reproduced"] for row in observations.values()) else "blocked"


class DiagnosticEvidence:
    def __init__(self, path: Path, sha: str):
        self.path, self.root, self.sha = path, path.parent, sha
        self.report = mapping(json.loads(path.read_text(encoding="utf-8")), "Invalid diagnostic result")
        self.files = {}

    def reference(self, value: object) -> dict:
        checked = checked_artifact(self.root, value)
        require(self.files.get(checked["path"]) == checked, "Diagnostic reference is absent from manifest")
        return checked

    def read(self, reference: object):
        checked = self.reference(reference)
        return json.loads((self.root / checked["path"]).read_text(encoding="utf-8"))

    def envelope(self) -> None:
        report = self.report
        require(report["schema_version"] == SCHEMA and report["diagnostic_status"] == "completed",
                "Diagnostic did not complete")
        require(report["release_approved"] is False and report.get("error") is None,
                "Diagnostic cannot approve release or hide an error")
        validate_sha(self.sha, report["tested_sha"])
        for key in ("source_before", "source_after"):
            validate_sha(self.sha, report[key]["tested_sha"])
            require(report[key]["tracked_and_untracked_source_clean"] is True, "Dirty diagnostic source")
        require(report["configuration"] == CONFIGURATION, "Diagnostic configuration differs")
        self.started, self.finished = timestamp(report["started_at_utc"]), timestamp(report["finished_at_utc"])
        require(self.started <= self.finished, "Diagnostic chronology differs")
        require(report["environment"]["windows_reference_verified"] is False, "Diagnostic is not a Windows reference")
        command = mapping(report["command"], "Missing actual command")
        argv = command["argv"]
        require(re.fullmatch(r"python[0-9.]*", Path(argv[0]).name),
                "Missing actual Python command")
        require(argv[1:] == ["-m", "tools.probe_calendar_import_gap", "--expected-sha", self.sha,
                            "--output", report["execution_root"]], "Diagnostic command differs")
        require(command["cwd"] == report["checkout_root"], "Diagnostic checkout differs")
        require(type(command["returncode"]) is int and command["returncode"] == 0, "Diagnostic command did not complete")
        checkout, output = Path(report["checkout_root"]), Path(report["execution_root"])
        require(checkout.is_absolute() and output.is_absolute() and not output.is_relative_to(checkout),
                "Diagnostic output must be outside checkout")

    def inventory(self) -> None:
        for reference in sequence(self.report["artifacts"], "Missing diagnostic artifacts"):
            checked = checked_artifact(self.root, reference)
            require(checked["path"] not in self.files and checked["path"] != self.path.name,
                    "Duplicate diagnostic artifact")
            self.files[checked["path"]] = checked
        sources = sequence(self.report["source_files"], "Missing pinned source copies")
        require(Counter(row["source_path"] for row in sources) == Counter(SOURCE_FILES),
                "Diagnostic source inventory differs")
        for row in sources:
            copied = self.reference(row["artifact"])
            require(copied["path"] == "source/" + row["source_path"], "Source copy path differs")
            require(copied["sha256"] == sha256_file(ROOT / row["source_path"]), "Copied source differs")

    def case(self, identity: str) -> dict:
        entry = self.report["cases"][identity]
        require(entry["diagnostic_status"] == "completed" and entry.get("error") is None,
                "Diagnostic case did not complete")
        expected = {"input": "input.json", "http": "http.json", "snapshots": "snapshots.json",
                    "observations": "observations.json", "database": "run.db"}
        require(set(entry["evidence"]) == set(expected), "Diagnostic case evidence differs")
        refs = {key: self.reference(value) for key, value in entry["evidence"].items()}
        for key, basename in expected.items():
            require(refs[key]["path"] == "cases/" + identity + "/" + basename, "Wrong case evidence path")
        input_path = self.root / refs["input"]["path"]
        validate_source_input(input_path, (entry["source_before_sha256"], entry["source_after_sha256"]))
        capture = {"http": self.read(refs["http"]), "snapshots": self.read(refs["snapshots"]),
                   "source_document": source_document(input_path).model_dump(mode="json")}
        checker = CapturedCase(identity, capture)
        observed = checker.validate()
        require(self.started <= checker.times[0][0] <= checker.times[-1][1] <= self.finished,
                "Case lies outside diagnostic interval")
        require(observed == self.read(refs["observations"]), "Reported observations differ from actual captures")
        require(read_evidence_signed_rows(self.root, refs["database"], self.files, checker.scope)
                == checker.final["saved_rows"], "Final SQLite differs from captured Saved rows")
        return observed

    def validate(self) -> dict:
        self.envelope()
        self.inventory()
        require(set(self.report["cases"]) == set(CASES), "Diagnostic case set differs")
        observations = {case: self.case(case) for case in CASES}
        require(self.report["acceptance_status"] == acceptance_status(observations),
                "Diagnostic hides the actual acceptance outcome")
        return {**self.report, "verified_observations": observations}


def validate_diagnostic(path: Path, expected_sha: str) -> dict:
    source_identity(expected_sha)
    checked_artifact(path.parent, {
        "path": path.name, "sha256": sha256_file(path), "bytes": path.stat().st_size,
    })
    return DiagnosticEvidence(path, expected_sha).validate()
