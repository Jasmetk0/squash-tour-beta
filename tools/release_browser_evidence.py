"""Validate captured manual-pair browser evidence without granting acceptance."""
from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import quote, urlsplit

from tools.release_browser_readiness import (
    STOCK_CAPABILITY_PATH, STOCK_CAPABILITY_URL, known_prerequisite_error,
    known_stock_capability_absence, known_stock_capability_navigation_abort,
)
from tools.release_evidence import artifact, json_digest, validate_sha

SCHEMA = "prealpha_manual_pair_browser_evidence.v1"
INPUT_SCHEMA = "prealpha_manual_pair_browser_input.v1"
BLOCKER = "MANUAL_PAIR_NOT_AVAILABLE_TO_RUN"
API_CODE = "calendar_match_state_conflict"
DETAIL = "Calendar match requires a fully Saved v2 initial population"
AUTHORING_GAP = "Create and Import: not yet connected to canonical Working Draft"
STAGES = (
    ("empty_run_browser", "passed"),
    ("global_manual_players", "passed"),
    ("run_player_selection", "blocked"),
    ("standalone_match", "pending"),
    ("explicit_save", "pending"),
    ("process_restart", "pending"),
    ("historical_integrity", "pending"),
)
STAGE_ROLES = {
    "empty_run_browser": ("empty_run_dom", "empty_run_screenshot", "saved_before", "created_run"),
    "global_manual_players": ("manual_players_dom", "manual_players_screenshot", "created_player_a", "created_player_b"),
    "run_player_selection": (
        "run_adoption_dom", "run_adoption_screenshot", "native_inspection",
        "history_before", "history_after", "saved_after", "run_players_dom", "run_players_screenshot",
    ),
}
REQUIRED_ROLES = {
    "network", "database", "registry", "backend_log", "frontend_log",
    "empty_run_dom", "empty_run_screenshot", "manual_players_dom",
    "manual_players_screenshot", "run_adoption_dom", "run_adoption_screenshot",
    "history_before", "history_after", "native_inspection", "saved_before", "saved_after",
    "created_run", "created_player_a", "created_player_b", "run_players_dom", "run_players_screenshot",
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def object_value(value: object, message: str) -> dict:
    require(isinstance(value, dict), message)
    return value


def nonempty_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


class DocumentText(HTMLParser):
    """Extract document text; actual visibility is asserted by the browser driver."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag in {"script", "style"}:
            self.ignored += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.ignored = max(0, self.ignored - 1)

    def handle_data(self, data: str) -> None:
        if not self.ignored:
            self.parts.append(data)


def document_text(value: str) -> str:
    parser = DocumentText()
    parser.feed(value)
    parser.close()
    return " ".join("".join(parser.parts).split())


def native_path(identities: dict) -> str:
    run = quote(identities["run_id"], safe="")
    branch = quote(identities["branch_id"], safe="")
    return f"/admin/runs/{run}/branches/{branch}/authoritative-simulation/calendar-standalone-match"


class ManualPairEvidence:
    def __init__(self, path: Path, expected_sha: str):
        path = path.absolute()
        self.root = path.parent
        artifact(self.root, path)
        self.report = object_value(
            json.loads(path.read_text(encoding="utf-8")), "Browser report is not an object"
        )
        self.expected_sha = expected_sha
        self.files: dict[str, dict] = {}
        self.fixture: dict = {}
        self.identities: dict = {}

    def validate(self) -> dict:
        self.validate_completion()
        self.validate_source()
        self.validate_configuration()
        self.validate_files()
        self.validate_input()
        self.validate_identities()
        self.validate_stages()
        self.validate_mutations()
        BrowserTraffic(self).validate()
        self.validate_blocker()
        return self.report

    def validate_completion(self) -> None:
        require(self.report.get("schema_version") == SCHEMA, "Wrong browser evidence schema")
        require(
            self.report.get("probe_status") == "completed"
            and self.report.get("acceptance_status") == "blocked",
            "V1 validates a completed blocked observation only; acceptance is not passed",
        )
        for name in ("browser_errors", "pageerrors", "server_errors"):
            require(self.report.get(name) == [], "Unexpected or unrecorded browser errors: " + name)
        require(
            self.report.get("release_approved", False) is False,
            "Browser evidence cannot grant release approval",
        )

    def validate_source(self) -> None:
        validate_sha(self.expected_sha, self.report.get("tested_sha"))
        require(self.report.get("expected_sha") == self.expected_sha, "Browser expected SHA changed")
        for name in ("source_before", "source_after"):
            source = object_value(self.report.get(name), "Missing browser source check: " + name)
            validate_sha(self.expected_sha, source.get("tested_sha"))
            require(
                source.get("tracked_and_untracked_source_clean") is True,
                "Browser source was not clean before and after execution",
            )

    def validate_configuration(self) -> None:
        configuration = object_value(
            self.report.get("configuration"), "Missing browser configuration"
        )
        require(bool(configuration), "Empty browser configuration")
        require(
            json_digest(configuration) == self.report.get("configuration_sha256"),
            "Browser configuration digest changed",
        )

    def checked_reference(self, reference: object) -> dict:
        reference = object_value(reference, "Missing browser artifact reference")
        require(nonempty_text(reference.get("path")), "Browser artifact omits its path")
        actual = artifact(self.root, Path(reference["path"]))
        require(
            all(reference.get(key) == actual[key] for key in ("path", "sha256", "bytes")),
            "Browser artifact does not match its recorded bytes",
        )
        return actual

    def validate_files(self) -> None:
        references = object_value(self.report.get("artifacts"), "Missing browser artifacts")
        require(REQUIRED_ROLES <= references.keys(), "Browser evidence omits required artifact roles")
        self.files = {role: self.checked_reference(ref) for role, ref in references.items()}
        paths = [reference["path"] for reference in self.files.values()]
        require(len(paths) == len(set(paths)), "Browser artifact roles must not alias one file")

    def read_json(self, role: str) -> object:
        path = self.root / self.files[role]["path"]
        return json.loads(path.read_text(encoding="utf-8"))

    def read_text(self, role: str) -> str:
        return (self.root / self.files[role]["path"]).read_text(encoding="utf-8")

    def validate_input(self) -> None:
        reference = self.checked_reference(self.report.get("input"))
        self.fixture = object_value(
            json.loads((self.root / reference["path"]).read_text(encoding="utf-8")),
            "Browser input is not an object",
        )
        require(self.fixture.get("schema_version") == INPUT_SCHEMA, "Wrong browser input schema")
        creation = object_value(self.fixture.get("create_run"), "Missing browser Run input")
        require(nonempty_text(creation.get("display_name")), "Browser Run has no input name")
        players = self.fixture.get("players")
        require(isinstance(players, list) and len(players) == 2, "Browser input requires two players")
        for player in players:
            object_value(player, "Malformed manual player input")
            require(
                nonempty_text(player.get("player_id")) and nonempty_text(player.get("name")),
                "Manual player input omits identity",
            )
        require(len({p["player_id"] for p in players}) == 2, "Manual player IDs are not distinct")
        require(len({p["name"] for p in players}) == 2, "Manual player names are not distinct")

    def validate_identities(self) -> None:
        self.identities = object_value(self.report.get("identities"), "Missing browser identities")
        for name in ("run_id", "branch_id", "initial_saved_revision_id"):
            require(nonempty_text(self.identities.get(name)), "Browser identity missing: " + name)
        expected = [player["player_id"] for player in self.fixture["players"]]
        require(
            self.identities.get("manual_player_ids") == expected,
            "Observed manual players do not match exact input identities",
        )

    def validate_stages(self) -> None:
        stages = self.report.get("stages")
        require(isinstance(stages, list) and len(stages) == len(STAGES), "Missing browser stage chain")
        for stage, (identity, status) in zip(stages, STAGES, strict=True):
            stage = object_value(stage, "Malformed browser stage")
            require(
                (stage.get("id"), stage.get("status")) == (identity, status),
                "Browser stage claims an unperformed or different journey",
            )
            self.validate_stage_files(stage, identity)

    def validate_stage_files(self, stage: dict, identity: str) -> None:
        references = stage.get("evidence", [])
        require(isinstance(references, list), "Browser stage evidence is not a list")
        observed = [self.checked_reference(reference) for reference in references]
        registered = {reference["path"]: reference for reference in self.files.values()}
        for reference in observed:
            require(registered.get(reference["path"]) == reference, "Unregistered browser stage evidence")
        required_paths = {self.files[role]["path"] for role in STAGE_ROLES.get(identity, ())}
        require(
            required_paths <= {reference["path"] for reference in observed},
            "Browser stage omits its direct DOM/screenshot/HTTP evidence",
        )
        if identity not in STAGE_ROLES:
            require(not observed, "Unexecuted gameplay stage cannot claim execution artifacts")

    def validate_mutations(self) -> None:
        mutations = self.report.get("mutations")
        require(isinstance(mutations, list) and len(mutations) == 3, "Unexpected browser mutation count")
        expected = [
            ("/run-containers", 201, self.fixture["create_run"]),
            *[("/admin/players/custom", 200, player) for player in self.fixture["players"]],
        ]
        for mutation, (path, status, payload) in zip(mutations, expected, strict=True):
            mutation = object_value(mutation, "Malformed browser mutation")
            require(
                (mutation.get("method"), mutation.get("path"), mutation.get("status"))
                == ("POST", path, status),
                "Browser mutation route or status differs from reviewed UI actions",
            )
            require(mutation.get("request_body") == payload, "Browser mutation changed the exact input")

    def validate_blocker(self) -> None:
        blocker = object_value(self.report.get("blocker"), "Missing observed browser blocker")
        require(
            (blocker.get("code"), blocker.get("http_status"), blocker.get("api_code"), blocker.get("detail"))
            == (BLOCKER, 409, API_CODE, DETAIL),
            "Browser result does not identify the observed product blocker",
        )
        require(
            blocker.get("manual_player_ids") == self.identities["manual_player_ids"],
            "Browser blocker belongs to another pair",
        )
        require(blocker.get("initial_saved_unchanged") is True, "Browser probe changed initial Saved")
        self.validate_attempted_routes(blocker)
        ui_status = blocker.get("ui_status")
        require(isinstance(ui_status, str) and DETAIL in ui_status, "Product blocker was not visible in UI")
        require(DETAIL in document_text(self.read_text("run_adoption_dom")), "Saved DOM omits the visible blocker")
        self.validate_inspection()
        self.validate_history()
        self.validate_initial_saved()

    def validate_attempted_routes(self, blocker: dict) -> None:
        run = quote(self.identities["run_id"], safe="")
        expected = {"authoring_route": f"/admin/runs/{run}/players", "attempted_route": f"/admin/runs/{run}/simulate"}
        for field, path in expected.items():
            value = blocker.get(field)
            require(nonempty_text(value) and urlsplit(value).path == path, "Browser blocker route belongs to another Run")
        require(blocker.get("authoring_ui_status") == AUTHORING_GAP, "Missing direct manual-authoring UI blocker")
        require(AUTHORING_GAP in document_text(self.read_text("run_players_dom")), "Saved Run Players DOM omits the authoring gap")

    def validate_initial_saved(self) -> None:
        saved = object_value(self.read_json("saved_before"), "Missing initial Saved detail")
        require(saved == self.read_json("saved_after"), "Initial Saved detail changed during browser attempt")
        require(
            saved.get("revision_id") == self.identities["initial_saved_revision_id"]
            and saved.get("parent_revision_id", "missing") is None,
            "Browser detail does not identify a parentless initial Saved revision",
        )
        payload = object_value(saved.get("payload"), "Initial Saved detail omits payload")
        require(payload.get("content") == {}, "Browser Run did not begin with empty content")

    def validate_history(self) -> None:
        before = object_value(self.read_json("history_before"), "Missing initial Saved history")
        require(before == self.read_json("history_after"), "Actual Saved history changed during the blocked browser attempt")
        require(
            (before.get("run_id"), before.get("branch_id"))
            == (self.identities["run_id"], self.identities["branch_id"]),
            "Browser history belongs to another Run/Branch",
        )
        require(
            before.get("saved_head_revision_id") == self.identities["initial_saved_revision_id"],
            "Browser history belongs to another initial Saved revision",
        )
        revisions = before.get("saved_revisions")
        require(isinstance(revisions, list) and len(revisions) == 1, "Browser history must retain exactly the initial Save")
        revision = object_value(revisions[0], "Malformed initial Saved history entry")
        require(
            revision.get("revision_id") == self.identities["initial_saved_revision_id"],
            "Browser history entry differs from its initial Saved HEAD",
        )

    def validate_inspection(self) -> None:
        inspection = object_value(self.read_json("native_inspection"), "Missing native inspection response")
        require(
            (inspection.get("path"), inspection.get("status")) == (native_path(self.identities), 409),
            "Native inspection belongs to another Run/Branch or status",
        )
        body = object_value(inspection.get("body"), "Native inspection omits response body")
        detail = object_value(body.get("detail"), "Native inspection omits structured error")
        require(
            (detail.get("code"), detail.get("message")) == (API_CODE, DETAIL),
            "Raw HTTP evidence does not substantiate the claimed blocker",
        )


class BrowserTraffic:
    """Bind the report to actual browser traffic and the persisted global pair."""
    def __init__(self, evidence: ManualPairEvidence):
        self.evidence = evidence
        self.report = evidence.report
        self.fixture = evidence.fixture
        self.identities = evidence.identities

    def validate(self) -> None:
        network = self.evidence.read_json("network")
        require(isinstance(network, list) and bool(network), "Missing captured browser network")
        for record in network:
            self.validate_record(record)
        if "observed_prerequisite_reads" in self.report:
            observed = [record for record in network if known_prerequisite_error(record, self.identities)]
            require(
                self.report["observed_prerequisite_reads"] == observed,
                "Reported prerequisites differ from raw browser network",
            )
        stock_reads = [record for record in network if known_stock_capability_absence(record)]
        if any(known_stock_capability_navigation_abort(record) for record in network):
            require(bool(stock_reads), "Aborted stock Gen II capability GET lacks completed absence response")
        if stock_reads or "observed_stock_gen2_capability_reads" in self.report:
            require(
                self.report.get("observed_stock_gen2_capability_reads") == stock_reads,
                "Reported stock Gen II capability reads differ from raw browser network",
            )
        writes = [record for record in network if self.is_write(record)]
        require(writes == self.report["mutations"], "Captured network writes differ from claimed UI mutations")
        run = self.capture("created_run", writes[0])
        require(
            (run.get("run_id"), run.get("viewer_branch_id"))
            == (self.identities["run_id"], self.identities["branch_id"]),
            "Captured Run response differs from observed Run/Branch",
        )
        players = self.created_players(writes)
        self.validate_registry(players)
        self.validate_native_capture(network)

    @staticmethod
    def is_write(record: dict) -> bool:
        return record["method"] not in {"GET", "HEAD", "OPTIONS"}

    def validate_record(self, value: object) -> None:
        record = object_value(value, "Malformed captured network record")
        require(nonempty_text(record.get("method")), "Network record omits HTTP method")
        require(nonempty_text(record.get("path")), "Network record omits HTTP path")
        require(
            record.get("source") in {"browser", "observer_read_only_http"},
            "Network record has an unknown request source",
        )
        if record.get("url") == STOCK_CAPABILITY_URL or record.get("path") == STOCK_CAPABILITY_PATH:
            require(
                known_stock_capability_absence(record) or known_stock_capability_navigation_abort(record),
                "Unexpected stock Gen II capability response",
            )
            return
        if record.get("failure"):
            self.validate_aborted_read(record)
            return
        status = record.get("status")
        require(type(status) is int, "Network response omits HTTP status")
        if status >= 400:
            self.validate_known_http_error(record)
        else:
            require(200 <= status < 400, "Unexpected browser HTTP status")
        if self.is_write(record):
            require(record["source"] == "browser", "A hidden observer mutation cannot supply UI evidence")

    @staticmethod
    def validate_aborted_read(record: dict) -> None:
        require(
            record.get("source") == "browser"
            and record.get("method") in {"GET", "HEAD"}
            and record.get("failure") == "net::ERR_ABORTED",
            "Captured browser request failed; aborted writes cannot supply UI evidence",
        )

    def validate_known_http_error(self, record: dict) -> None:
        require(
            known_prerequisite_error(record, self.identities),
            "Captured unexpected HTTP error is not an exact observed prerequisite",
        )

    def capture(self, role: str, record: dict) -> dict:
        capture = object_value(self.evidence.read_json(role), "Missing raw browser capture: " + role)
        for key in ("method", "path", "status", "source", "request_body"):
            require(capture.get(key) == record.get(key), "Browser capture differs from network: " + role)
        body = object_value(capture.get("body"), "Browser capture omits JSON response: " + role)
        require(body == record.get("response_body"), "Captured response body differs from network: " + role)
        return body

    def created_players(self, writes: list[dict]) -> list[dict]:
        players = []
        roles = ("created_player_a", "created_player_b")
        for index, role in enumerate(roles):
            player = self.capture(role, writes[index + 1])
            self.validate_profile(player, self.fixture["players"][index])
            players.append(player)
        return players

    @staticmethod
    def validate_profile(player: dict, authored: dict) -> None:
        profile = {key: value for key, value in authored.items() if key not in {"actor", "reason"}}
        if "country_code" in authored:
            profile["nationality"] = authored.get("nationality") or authored["country_code"]
        require(
            all(player.get(key) == value for key, value in profile.items()),
            "Captured player profile differs from exact authored input",
        )
        require(
            player.get("generation_source") == "manual"
            and player.get("manual_override") is True and player.get("locked") is True,
            "Captured player was not authored as a locked manual player",
        )

    def validate_registry(self, players: list[dict]) -> None:
        registry = object_value(self.evidence.read_json("registry"), "Missing raw global registry")
        stored = registry.get("players")
        require(isinstance(stored, list) and len(stored) == 2, "Registry does not contain exactly the authored pair")
        for record in stored:
            object_value(record, "Malformed persisted player profile")
        expected = {player["player_id"]: player for player in players}
        actual = {player.get("player_id"): player for player in stored}
        require(actual == expected, "Persisted registry differs from captured manual player responses")

    def validate_native_capture(self, network: list[dict]) -> None:
        matches = [
            record for record in network
            if (record.get("method"), record.get("path"), record.get("status"), record.get("source"))
            == ("GET", native_path(self.identities), 409, "browser")
        ]
        require(bool(matches), "Known native blocker was not captured from a browser request")
        inspection = self.evidence.read_json("native_inspection")
        require(any(
            all(inspection.get(key) == record.get(key) for key in ("method", "path", "status", "source", "request_body"))
            and inspection.get("body") == record.get("response_body")
            for record in matches
        ), "Native inspection artifact does not match captured browser traffic")


def validate_manual_pair_report(path: Path, expected_sha: str) -> dict:
    """Return a verified blocked observation; never interprets it as acceptance."""
    return ManualPairEvidence(path, expected_sha).validate()
