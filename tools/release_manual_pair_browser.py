"""Capture the bounded real Chromium manual-pair blocker at an exact source SHA.

Exit zero means the diagnostic evidence was captured and validated. It never
means the manual-pair acceptance passed. This version deliberately requires the
observed global-player -> Saved-v2 connection blocker; an unfamiliar result fails
the probe until a complete browser/Save/restart adapter is reviewed.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import time
import traceback
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from tools.release_evidence import (
    ROOT, CommandSpec, artifact, environment, json_digest, prepare_output,
    sha256_file, source_identity, stop_process_tree, utc_now, write_json,
)

BASE_URL = "http://127.0.0.1:5173"
API_URL = "http://127.0.0.1:8001"
BLOCKER_MESSAGE = "Calendar match requires a fully Saved v2 initial population"
AUTHORING_MESSAGE = "Create and Import: not yet connected to canonical Working Draft"
STAGES = (
    "empty_run_browser", "global_manual_players", "run_player_selection",
    "standalone_match", "explicit_save", "process_restart", "historical_integrity",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def input_fixture() -> dict:
    players = []
    for suffix in ("A", "B"):
        players.append({
            "name": "Browser Manual " + suffix,
            "player_id": "BROWSER-MANUAL-" + suffix,
            "country_code": "GER", "nationality": "GER",
            "birth_year": 1976, "birth_year_week": 1,
            "current_ability": 70, "potential_ability": 82,
            "potential_tier": "B", "career_stage": "prime",
            "play_style": "balanced", "archetype": "all_court",
            "attributes": {
                key: 70 for key in (
                    "technique", "movement", "physical", "mental",
                    "consistency", "clutch", "recovery",
                )
            },
            "hidden_career_traits": {
                "potential_ceiling": 82, "growth_curve": "steady",
                "professionalism": 0.7, "ambition": 0.7,
                "travel_tolerance": 0.6, "schedule_aggression": 0.5,
                "injury_proneness": 0.25, "resilience": 0.7,
            },
            "reason": "Internal manual-pair browser reproduction",
            "created_for_season": "2000/2001",
        })
    return {
        "schema_version": "prealpha_manual_pair_browser_input.v1",
        "create_run": {"display_name": "Internal browser manual pair acceptance"},
        "players": players,
        "planned_match": {"seed": 777, "execution": "not_reached"},
    }


def source_config_hashes() -> dict:
    paths = [
        ROOT / "config/world_packages/official_fax_world",
        ROOT / "config/world_packages/real_world",
        ROOT / "config/player_generation",
        ROOT / "config/balance/entry_tuning.json",
    ]
    files = []
    for path in paths:
        files.extend(sorted(path.rglob("*")) if path.is_dir() else [path])
    return {
        path.relative_to(ROOT).as_posix(): sha256_file(path)
        for path in files if path.is_file()
    }


class ProbeEvidence:
    def __init__(self, output: Path, expected_sha: str):
        self.output = output
        self.report = {
            "schema_version": "prealpha_manual_pair_browser_evidence.v1",
            "expected_sha": expected_sha, "tested_sha": None,
            "probe_status": "running", "acceptance_status": "pending",
            "release_approved": False,
            "started_at_utc": utc_now(), "finished_at_utc": None,
            "source_before": {}, "source_after": {},
            "configuration": {
                "factory": "scripts/admin_first_tournament_smoke.py:create_smoke_app",
                "runtime_root": str(output / "runtime"),
                "base_url": BASE_URL, "api_url": API_URL,
                "browser": "Chromium", "http_timeout_seconds": 120,
                "ui_timeout_ms": 30000, "startup_timeout_seconds": 90,
                "fixture_scope": (
                    "Copied existing source Worlds and disposable global registries; "
                    "no initial players or sporting state injected into the Run"
                ),
                "processes": [],
            },
            "configuration_sha256": None, "input": {}, "identities": {},
            "stages": [
                {"id": stage, "status": "pending", "evidence": []}
                for stage in STAGES
            ],
            "artifacts": {}, "mutations": [], "blocker": None,
            "browser_errors": [], "pageerrors": [], "server_errors": [],
            "environment": environment(
                "Real source API/SQLite and Chromium diagnostic, isolated global config; "
                "no full manual-pair or reference-machine acceptance"
            ),
        }
        self.rows = {row["id"]: row for row in self.report["stages"]}
        self.fixture = input_fixture()
        self.report["input"] = self.save("input", self.fixture)
        self.network = []
        self.console = []
        self.flush()

    def flush(self) -> None:
        self.report["configuration_sha256"] = json_digest(self.report["configuration"])
        write_json(self.output / "result.json", self.report)

    def save(self, role: str, data: object) -> dict:
        path = self.output / (role + ".json")
        write_json(path, data)
        return self.add(role, path)

    def add(self, role: str, path: Path) -> dict:
        result = artifact(self.output, path)
        self.report["artifacts"][role] = result
        return result

    @contextmanager
    def stage(self, name: str, status: str):
        row = self.rows[name]
        row.update(status="running", started_at_utc=utc_now())
        started = time.perf_counter()
        self.flush()
        try:
            yield row
            row["status"] = status
        except Exception:
            row["status"] = "failed"
            raise
        finally:
            row.update(
                finished_at_utc=utc_now(),
                elapsed_seconds=time.perf_counter() - started,
            )
            self.flush()

    def snapshot(self, page, label: str) -> list:
        image = self.output / (label + ".png")
        dom = self.output / (label + ".html")
        page.screenshot(path=str(image), full_page=True)
        dom.write_text(page.content(), encoding="utf-8")
        return [self.add(label + "_screenshot", image), self.add(label + "_dom", dom)]

    def browser_response(self, response) -> None:
        if not response.url.startswith(API_URL + "/"):
            return
        request = response.request
        item = {
            "method": request.method, "path": urlsplit(response.url).path,
            "url": response.url, "status": response.status,
            "observed_at_utc": utc_now(), "source": "browser",
            "request_body": json.loads(request.post_data) if request.post_data else None,
        }
        if response.status >= 400 or request.method not in {"GET", "HEAD", "OPTIONS"}:
            try:
                item["response_body"] = response.json()
            except Exception as error:
                item["body_read_error"] = str(error)
                self.report["browser_errors"].append(item)
        self.network.append(item)
        if response.status >= 500:
            self.report["server_errors"].append(item)
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            self.report["mutations"].append(item)

    def browser_request_failed(self, request) -> None:
        failure = request.failure or "Unknown browser request failure"
        record = {
            "method": request.method, "url": request.url,
            "path": urlsplit(request.url).path, "status": None,
            "source": "browser", "failure": failure, "observed_at_utc": utc_now(),
        }
        self.network.append(record)
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            self.report["mutations"].append(record)
        if request.method not in {"GET", "HEAD"} or failure != "net::ERR_ABORTED":
            self.report["browser_errors"].append(record)

    def browser_console(self, message) -> None:
        self.console.append({
            "type": message.type, "text": message.text,
            "location": message.location, "observed_at_utc": utc_now(),
        })

    def verify_console(self) -> None:
        ids = self.report["identities"]
        prefix = (
            "/admin/runs/" + quote(ids["run_id"], safe="")
            + "/branches/" + quote(ids["branch_id"], safe="")
            + "/authoritative-simulation/"
        )
        codes = {
            prefix + "calendar-standalone-match": "calendar_match_state_conflict",
            prefix + "calendar-opening-knockout": "calendar_knockout_state_conflict",
        }
        for message in self.console:
            if message["type"] != "error":
                continue
            url = message["location"].get("url", "")
            path = urlsplit(url).path
            code = codes.get(path)
            known = (
                url.startswith(API_URL + "/") and code is not None
                and message["text"].startswith(
                    "Failed to load resource: the server responded with a status of 409"
                )
                and any(
                    (record.get("method"), record.get("path"), record.get("status"))
                    == ("GET", path, 409)
                    and record.get("response_body", {}).get("detail") == {
                        "code": code, "message": BLOCKER_MESSAGE,
                    }
                    for record in self.network
                )
            )
            message["classification"] = (
                "captured_known_readiness_http409" if known else "unexpected_console_error"
            )
            if not known:
                self.report["browser_errors"].append(message)

    def capture_response(self, label: str, response) -> dict:
        body = response.json()
        path = urlsplit(response.url).path
        for item in reversed(self.network):
            if (item.get("source"), item.get("method"), item.get("path")) == (
                "browser", response.request.method, path
            ) and "response_body" not in item:
                item["response_body"] = body
                break
        self.save(label, {
            "path": urlsplit(response.url).path,
            "method": response.request.method, "status": response.status,
            "body": body, "source": "browser",
            "request_body": (json.loads(response.request.post_data)
                             if response.request.post_data else None),
        })
        return body

    def read(self, page, path: str) -> dict:
        response = page.request.get(API_URL + path, timeout=120000)
        require(response.status == 200, "Read-only observer failed at " + path)
        body = response.json()
        self.network.append({
            "method": "GET", "path": path, "status": response.status,
            "source": "observer_read_only_http", "observed_at_utc": utc_now(),
        })
        return body

    def fail(self, error: BaseException) -> None:
        self.report.update(probe_status="failed", acceptance_status="failed")
        self.report["error"] = type(error).__name__ + ": " + str(error)
        path = self.output / "failure.txt"
        path.write_text(traceback.format_exc(), encoding="utf-8")
        self.add("failure", path)


class LocalProcesses:
    def __init__(self, evidence: ProbeEvidence):
        self.evidence = evidence
        self.children = []
        self.started = {}

    @staticmethod
    def check_ports() -> None:
        for port in (8001, 5173):
            with socket.socket() as probe:
                probe.bind(("127.0.0.1", port))

    def spawn(self, spec: CommandSpec) -> None:
        spec.validate()
        record = spec.initial_record()
        record["port"] = 8001 if spec.label == "backend" else 5173
        self.evidence.report["configuration"]["processes"].append(record)
        self.evidence.flush()
        log_path = self.evidence.output / (spec.label + ".log")
        stream = log_path.open("xb")
        options = (
            {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
            if sys.platform == "win32" else {"start_new_session": True}
        )
        try:
            process = subprocess.Popen(
                spec.argv, cwd=spec.cwd,
                env={**os.environ, **(spec.env_overrides or {})},
                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT,
                shell=False, **options,
            )
        except BaseException:
            stream.close()
            raise
        self.children.append((process, stream, record, log_path, spec.label))
        record["pid"] = process.pid
        self.started[spec.label] = time.perf_counter()
        self.evidence.flush()

    def start(self) -> None:
        self.check_ports()
        runtime = self.evidence.output / "runtime"
        self.spawn(CommandSpec(
            argv=[sys.executable, "scripts/admin_first_tournament_smoke.py",
                  "--serve", str(runtime), "--port", "8001"],
            cwd=ROOT, label="backend", timeout=90,
            env_overrides={"PYTHONPATH": str(ROOT / "src"), "PYTHONOPTIMIZE": "0"},
        ))
        node = shutil.which("node")
        require(node is not None, "Node is not available")
        vite = ROOT / "web/node_modules/vite/bin/vite.js"
        require(vite.is_file(), "Install the reviewed frontend dependencies first")
        self.spawn(CommandSpec(
            argv=[node, str(vite), "--host", "127.0.0.1",
                  "--port", "5173", "--strictPort"],
            cwd=ROOT / "web", label="frontend", timeout=90,
            env_overrides={"VITE_API_BASE_URL": API_URL},
        ))
        self.wait_ready()

    def wait_ready(self) -> None:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            require(all(p.poll() is None for p, *_ in self.children),
                    "A local server exited before readiness")
            try:
                with urlopen(API_URL + "/health", timeout=2) as api:
                    healthy = api.status == 200
                with urlopen(BASE_URL + "/admin", timeout=2) as web:
                    ready = web.status == 200
                if healthy and ready:
                    for _, _, record, _, _ in self.children:
                        record["ready_at_utc"] = utc_now()
                        record["status"] = "running"
                    self.evidence.flush()
                    return
            except OSError:
                time.sleep(0.1)
        raise TimeoutError("Isolated API/Vite did not become ready in 90 seconds")

    def stop(self) -> None:
        failures = []
        for process, stream, record, path, label in reversed(self.children):
            try:
                record["returncode_before_shutdown"] = process.poll()
                record["shutdown_started_at_utc"] = utc_now()
                if record["returncode_before_shutdown"] is not None:
                    failures.append(label + " exited before deliberate shutdown")
                    record["status"] = "failed"
                    record["shutdown_action"] = "already_exited_no_signal_sent"
                else:
                    record["shutdown_action"] = "stop_owned_process_tree"
                    stop_process_tree(process)
                    record["status"] = "stopped"
                record["shutdown_completed"] = process.poll() is not None
                record["returncode"] = process.returncode
            except Exception as error:
                record["shutdown_completed"] = False
                record["status"] = "failed"
                failures.append(str(error))
            finally:
                record["finished_at_utc"] = utc_now()
                record["elapsed_seconds"] = time.perf_counter() - self.started[label]
                stream.close()
                record["log"] = self.evidence.add(label + "_log", path)
        self.evidence.flush()
        require(not failures, "Local process cleanup failed: " + "; ".join(failures))


class BrowserJourney:
    def __init__(self, evidence: ProbeEvidence, page):
        self.evidence, self.page = evidence, page
        self.run_id = self.branch_id = self.initial_id = ""

    def navigate(self, path: str) -> None:
        self.page.wait_for_load_state("networkidle")
        self.page.goto(BASE_URL + path)
        require(urlsplit(self.page.url).path == path, "Browser navigated to another route")

    def create_empty_run(self, row: dict) -> None:
        from playwright.sync_api import expect

        page = self.page
        self.navigate("/admin/runs/new")
        page.get_by_role("combobox", name="Language / Jazyk").select_option("en")
        expect(page.get_by_role("heading", name="Create Run", exact=True)).to_be_visible()
        page.get_by_label("Unique Run name").fill(
            self.evidence.fixture["create_run"]["display_name"]
        )
        with page.expect_response(
            lambda r: r.request.method == "POST"
            and urlsplit(r.url).path == "/run-containers"
        ) as created:
            page.get_by_role("button", name="Create isolated Run").click()
        require(created.value.status == 201, "Browser empty Run creation failed")
        run = self.evidence.capture_response("created_run", created.value)
        self.run_id, self.branch_id = run["run_id"], run["viewer_branch_id"]
        expect(page.get_by_role("combobox", name="Admin active Branch")).to_be_visible()
        require(run["status"] == "working", "New Run did not start in Working")
        require(run["display_name"] == self.evidence.fixture["create_run"]["display_name"],
                "Created Run differs from the submitted name")
        expect(page.get_by_role("combobox", name="Admin active Run")).to_have_value(self.run_id)
        expect(page.get_by_role("combobox", name="Admin active Branch")).to_have_value(self.branch_id)
        self.history_path = (
            "/run-containers/" + quote(self.run_id, safe="") + "/branches/"
            + quote(self.branch_id, safe="") + "/saved-revisions"
        )
        self.history = self.evidence.read(page, self.history_path)
        require(len(self.history["saved_revisions"]) == 1, "Initial lineage must have one Save")
        self.initial_id = self.history["saved_head_revision_id"]
        self.initial = self.evidence.read(page, self.history_path + "/" + self.initial_id)
        require(self.initial["parent_revision_id"] is None, "Initial Save has a parent")
        require(self.initial["payload"]["content"] == {}, "New Run is not empty")
        self.evidence.report["identities"].update({
            "run_id": self.run_id, "branch_id": self.branch_id,
            "initial_saved_revision_id": self.initial_id,
        })
        self.evidence.report["configuration"]["initial_run_metadata"] = run["metadata_json"]
        row["evidence"].extend(self.evidence.snapshot(page, "empty_run"))
        row["evidence"].extend([
            self.evidence.save("history_before", self.history),
            self.evidence.save("saved_before", self.initial),
            self.evidence.report["artifacts"]["created_run"],
        ])

    def create_one_player(self, player: dict) -> None:
        from playwright.sync_api import expect

        page = self.page
        form = page.get_by_role("article").filter(
            has=page.get_by_role("heading", name="Custom player form", exact=True)
        )
        for label, key in (
            ("Custom player ID optional", "player_id"), ("Name", "name"),
            ("Country code", "country_code"), ("Reason", "reason"),
        ):
            form.get_by_label(label, exact=True).fill(player[key])
        with page.expect_response(
            lambda r: r.request.method == "POST"
            and urlsplit(r.url).path == "/admin/players/custom"
        ) as response:
            form.get_by_role("button", name="Create custom player").click()
        require(response.value.status == 200, "Browser custom player creation failed")
        body = self.evidence.capture_response(
            "created_player_" + player["player_id"][-1].lower(), response.value
        )
        sent = json.loads(response.value.request.post_data or "null")
        require(sent == player, "Browser form submitted different player inputs")
        for key, value in player.items():
            if key != "reason":
                require(body.get(key) == value, "Custom player response changed " + key)
        require(body["manual_override"] is True and body["locked"] is True,
                "Created global player is not Manual/locked")
        expect(page.get_by_role("table", name="Initial player pool table")
               .get_by_text(player["name"], exact=True)).to_be_visible()

    def create_global_players(self, row: dict) -> None:
        from playwright.sync_api import expect

        self.navigate("/admin/players/database")
        expect(self.page.get_by_role(
            "heading", name="Players / Initial Pool", exact=True
        )).to_be_visible()
        for player in self.evidence.fixture["players"]:
            self.create_one_player(player)
        ids = [p["player_id"] for p in self.evidence.fixture["players"]]
        self.evidence.report["identities"]["manual_player_ids"] = ids
        pool = self.evidence.read(
            self.page, "/admin/players/initial-pool?season=2000%2F2001"
        )
        require(len(pool["players"]) == 2
                and {p["player_id"] for p in pool["players"]} == set(ids),
                "Disposable global pool differs from the authored pair")
        row["evidence"].append(self.evidence.save("global_pool", pool))
        row["evidence"].extend([
            self.evidence.report["artifacts"]["created_player_a"],
            self.evidence.report["artifacts"]["created_player_b"],
        ])
        row["evidence"].extend(self.evidence.snapshot(self.page, "manual_players"))

    def inspect_manual_player_ui(self) -> list:
        from playwright.sync_api import expect

        self.authoring_route = "/admin/runs/" + quote(self.run_id, safe="") + "/players"
        self.navigate(self.authoring_route)
        expect(self.page.get_by_role("combobox", name="Admin active Branch")).to_have_value(self.branch_id)
        notice = self.page.get_by_text(AUTHORING_MESSAGE, exact=True)
        expect(notice).to_be_visible()
        self.page.wait_for_load_state("networkidle")
        self.authoring_ui_status = notice.inner_text()
        return self.evidence.snapshot(self.page, "run_players")

    def observe_blocker(self, row: dict) -> None:
        from playwright.sync_api import expect

        row["evidence"].extend(self.inspect_manual_player_ui())
        root = "/admin/runs/" + quote(self.run_id, safe="")
        self.navigate(root + "/simulate")
        expect(self.page.get_by_role("button", name="Exhibition / Exhibice")).to_be_visible()
        native_path = (
            root + "/branches/" + quote(self.branch_id, safe="")
            + "/authoritative-simulation/calendar-standalone-match"
        )
        with self.page.expect_response(
            lambda r: r.request.method == "GET" and urlsplit(r.url).path == native_path
        ) as observed:
            self.page.get_by_role("button", name="Exhibition / Exhibice").click()
        response = observed.value
        body = self.evidence.capture_response("native_inspection", response)
        require(response.status == 409, "Expected manual-pair blocker changed; review actual evidence")
        require(body.get("detail") == {
            "code": "calendar_match_state_conflict", "message": BLOCKER_MESSAGE,
        }, "Observed a different native match failure")
        region = self.page.locator('section[aria-label="Calendar native standalone match"]')
        status = region.get_by_role("status")
        expect(status).to_contain_text(BLOCKER_MESSAGE)
        require(region.get_by_role("combobox").count() == 0,
                "Player selection is unexpectedly available")
        self.evidence.report["blocker"] = {
            "code": "MANUAL_PAIR_NOT_AVAILABLE_TO_RUN",
            "api_code": "calendar_match_state_conflict", "http_status": response.status,
            "detail": BLOCKER_MESSAGE, "ui_status": status.inner_text(),
            "authoring_ui_status": self.authoring_ui_status,
            "authoring_route": self.authoring_route,
            "attempted_route": urlsplit(self.page.url).path,
            "manual_player_ids": self.evidence.report["identities"]["manual_player_ids"],
            "initial_saved_unchanged": False,
        }
        self.page.wait_for_load_state("networkidle")
        row["evidence"].extend(self.evidence.snapshot(self.page, "run_adoption"))
        row["evidence"].append(self.evidence.report["artifacts"]["native_inspection"])
        self.verify_initial_history(row)

    def verify_initial_history(self, row: dict) -> None:
        after = self.evidence.read(self.page, self.history_path)
        saved = self.evidence.read(self.page, self.history_path + "/" + self.initial_id)
        row["evidence"].extend([
            self.evidence.report["artifacts"]["history_before"],
            self.evidence.save("history_after", after),
            self.evidence.save("saved_after", saved),
        ])
        require(after == self.history and saved == self.initial,
                "Manual global authoring or inspected Run UI changed Saved history")
        self.evidence.report["blocker"]["initial_saved_unchanged"] = True


def browser_capture(evidence: ProbeEvidence) -> None:
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        evidence.report["configuration"]["browser_version"] = browser.version
        context = browser.new_context(viewport={"width": 1440, "height": 1000})
        context.tracing.start(screenshots=True, snapshots=True, sources=True)
        page = context.new_page()
        page.set_default_timeout(30000)
        expect.set_options(timeout=30000)
        page.on("pageerror", lambda error: evidence.report["pageerrors"].append(str(error)))
        page.on("response", evidence.browser_response)
        page.on("console", evidence.browser_console)
        page.on("crash", lambda _: evidence.report["browser_errors"].append("Chromium page crashed"))
        page.on("requestfailed", evidence.browser_request_failed)
        page.on("dialog", lambda dialog: dialog.accept())
        try:
            flow = BrowserJourney(evidence, page)
            for name, action, result in (
                ("empty_run_browser", flow.create_empty_run, "passed"),
                ("global_manual_players", flow.create_global_players, "passed"),
                ("run_player_selection", flow.observe_blocker, "blocked"),
            ):
                with evidence.stage(name, result) as row:
                    action(row)
        except Exception:
            try:
                evidence.snapshot(page, "failure_page")
            except Exception:
                pass
            raise
        finally:
            try:
                context.tracing.stop(path=str(evidence.output / "browser_trace.zip"))
            finally:
                context.close()
                browser.close()
            trace = evidence.output / "browser_trace.zip"
            if trace.is_file():
                evidence.add("browser_trace", trace)


def attach_runtime_files(evidence: ProbeEvidence) -> None:
    for role, name in (
        ("database", "browser.sqlite"), ("database_wal", "browser.sqlite-wal"),
        ("database_shm", "browser.sqlite-shm"), ("registry", "initial_pool.json"),
    ):
        path = evidence.output / "runtime" / name
        if path.is_file():
            evidence.add(role, path)
    evidence.save("network", evidence.network)
    evidence.save("console", evidence.console)


def verify_registry(evidence: ProbeEvidence) -> None:
    registry = json.loads(
        (evidence.output / "runtime/initial_pool.json").read_text(encoding="utf-8")
    )
    players = registry["players"]
    expected = []
    for suffix in ("a", "b"):
        captured = json.loads(
            (evidence.output / ("created_player_" + suffix + ".json")).read_text(
                encoding="utf-8"
            )
        )
        expected.append(captured["body"])
    require(len(players) == 2, "Persisted disposable registry has unexpected players")
    require(
        {p["player_id"]: p for p in players} == {p["player_id"]: p for p in expected},
        "Persisted global players differ from actual browser creation responses",
    )


def finalize_source(evidence: ProbeEvidence) -> bool:
    try:
        evidence.report["source_after"] = source_identity(evidence.report["expected_sha"])
        original = evidence.output / "source_config_manifest.json"
        if original.is_file():
            require(source_config_hashes() == json.loads(original.read_text(encoding="utf-8")),
                    "Source input configuration was mutated")
        return True
    except Exception as error:
        evidence.fail(error)
        return False


def perform(evidence: ProbeEvidence) -> None:
    expected = evidence.report["expected_sha"]
    evidence.report["source_before"] = source_identity(expected)
    evidence.report["tested_sha"] = expected
    original = source_config_hashes()
    evidence.save("source_config_manifest", original)
    processes = LocalProcesses(evidence)
    try:
        processes.start()
        browser_capture(evidence)
        evidence.verify_console()
        require(not any(evidence.report[key] for key in (
            "browser_errors", "pageerrors", "server_errors",
        )), "Unexpected browser, JavaScript or server errors were observed")
    finally:
        processes.stop()
    verify_registry(evidence)
    require(source_config_hashes() == original, "Source input configuration was mutated")
    evidence.report["source_after"] = source_identity(expected)


def run(expected_sha: str, output: Path) -> int:
    evidence = ProbeEvidence(prepare_output(output), expected_sha)
    started = time.perf_counter()
    code = 1
    try:
        perform(evidence)
        attach_runtime_files(evidence)
        evidence.report.update(probe_status="completed", acceptance_status="blocked")
        evidence.report["finished_at_utc"] = utc_now()
        evidence.report["elapsed_seconds"] = time.perf_counter() - started
        evidence.flush()
        from tools.release_browser_evidence import validate_manual_pair_report
        validate_manual_pair_report(evidence.output / "result.json", expected_sha)
        code = 0
    except Exception as error:
        evidence.fail(error)
        attach_runtime_files(evidence)
        code = 1
    finally:
        if not finalize_source(evidence):
            code = 1
        evidence.report["finished_at_utc"] = utc_now()
        evidence.report["elapsed_seconds"] = time.perf_counter() - started
        evidence.flush()
    print(json.dumps({
        "tested_sha": evidence.report["tested_sha"],
        "probe_status": evidence.report["probe_status"],
        "acceptance_status": evidence.report["acceptance_status"],
        "blocker": evidence.report["blocker"],
        "result": str(evidence.output / "result.json"),
        "result_sha256": sha256_file(evidence.output / "result.json"),
    }, indent=2))
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    return run(args.expected_sha, args.output)


if __name__ == "__main__":
    raise SystemExit(main())
