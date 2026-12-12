"""HTTP-only source preparation for the small synthetic W30 release fixture."""

import hashlib

from tools.release_standalone import ROOT, _git, require

FIXTURE = {
    "schema_version": "prealpha_w30_input.v1",
    "fixture_id": "synthetic_four_player_w30.v1",
    "create_run": {
        "display_name": "Internal pre-alpha W30 acceptance",
        "calendar": {"weeks_per_year": 30, "season_start_year_week": 29,
                     "start_year": 2030, "season_count": 2},
    },
    "world_package_id": "official_fax_world",
    "generation": {"world_package_id": "official_fax_world", "seed": 802,
                   "target_pool_size": 4, "min_age": 30, "max_age": 35},
    "lifecycle_policy": {
        "policy_id": "admin-calendar-population-turn-pro.v87", "automatic_retirement_age": 46,
        "provenance": "Admin default for new Runs: Master v87 Turn Pro entry",
        "tour_entry_rule": "turn_pro.v87",
    },
    "opening": {"command_id": "release-w30-opening", "match_id": "release-w30-opening",
                "seed": 833},
    "sporting_week_seed": 431,
    "tour_seed": 231,
    "cup": {"edition_id": "release-w30-cup", "week": 29, "announcement_week": 3,
            "main_entrant_count": 4, "ranked": True, "validity_weeks": 30,
            "point_table": {"champion": 100, "finalist": 60, "semifinal": 30}},
}


def copy_world_sources(directory):
    """Supply unchanged tracked input files to the existing isolated server cwd."""
    source_directory = "config/world_packages/" + FIXTURE["world_package_id"]
    paths = sorted(path for path in _git("ls-files", "-z", "--", source_directory).split("\0") if path)
    require(bool(paths), "Tracked source World files are missing")
    files = []
    for relative in paths:
        source = ROOT / relative
        require(source.is_file() and not source.is_symlink(), "Source World file is not a regular file")
        data = source.read_bytes()
        destination = directory / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        files.append({"path": relative, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)})
    return {"schema_version": "prealpha_w30_source_files.v1",
            "source_directory": source_directory, "files": files}


def _empty_run(flow):
    created = flow.post("/run-containers", FIXTURE["create_run"], status=201)
    require(created["status"] == "working", "New Run must begin in Working")
    flow.capture("run_created", created)
    flow.rid, flow.bid = created["run_id"], created["viewer_branch_id"]
    flow.admin = f"/admin/runs/{flow.rid}/branches/{flow.bid}"
    flow.run = f"/run-containers/{flow.rid}/branches/{flow.bid}"
    flow.authority = flow.admin + "/authoritative-simulation"
    flow.population = f"/admin/players/runs/{flow.rid}/branches/{flow.bid}/initial-world"
    flow.tour = flow.admin + "/calendar-tour"
    flow.opening = flow.authority + "/calendar-opening-knockout"
    flow.continuation = flow.authority + "/calendar-continuation"
    flow.history = flow.run + "/saved-revisions"
    history = flow.get(flow.history + "?limit=200")
    require(len(history["saved_revisions"]) == 1, "Empty Run must have one initial Save")
    flow.head = history["saved_head_revision_id"]
    flow.initial_id = flow.head
    flow.initial_created = flow.get(flow.history + "/" + flow.initial_id)
    require(flow.initial_created["parent_revision_id"] is None, "Initial Save must be parentless")
    require(flow.initial_created["payload"]["content"] == {}, "New Run must be empty")
    flow.capture("initial_created", flow.initial_created)
    clock = created["metadata_json"]["run_calendar"]
    expected = {"schema_version": "run_calendar.v1", **FIXTURE["create_run"]["calendar"]}
    require(clock == expected, "Stored Run calendar differs from the W30 input")
    flow.evidence.report["configuration"] = {
        "run_calendar": clock, "population_size": 4, "http_timeout_seconds": 120,
        "fixture_scope": "synthetic_four_player_integration_not_reference_fax",
    }
    flow.evidence.report["identities"].update({
        "run_id": flow.rid, "branch_id": flow.bid,
        "initial_revision_id": flow.initial_id,
        "opening_match_id": FIXTURE["opening"]["match_id"],
        "cup_edition_id": FIXTURE["cup"]["edition_id"],
    })


def _world(flow):
    package = flow.admin + "/packages"
    source = package + "/source-world/" + FIXTURE["world_package_id"]
    preview = flow.post(source + "/preview", None)
    applied = flow.post(source + "/confirm", {
        "command_id": "release-w30-copy-world",
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "conflict_resolutions": {},
    })
    saved = flow.post(flow.run + "/working-draft/save",
                      {"expected_draft_version": applied["draft_version"]}, status=201)
    flow.head = saved["saved_revision"]["revision_id"]
    snapshot = flow.get(package)
    require(bool(snapshot["state"]["entities"]), "Copied World has no entities")
    fingerprints = sorted({item["source_package_fingerprint"]
                           for item in snapshot["state"]["entities"]})
    require(all(len(value) == 64 for value in fingerprints), "Missing source package identity")
    flow.package_fingerprint = snapshot["fingerprint"]
    reference = flow.capture("world_snapshot", snapshot)
    flow.evidence.report["configuration"].update({
        "world_package_id": FIXTURE["world_package_id"],
        "source_package_fingerprints": fingerprints,
        "run_package_fingerprint": snapshot["fingerprint"], "world_snapshot": reference,
    })


def _population(flow):
    draft = flow.get(flow.run + "/working-draft")
    request = {
        "command_id": "release-w30-population", "expected_saved_head": flow.head,
        "expected_draft_version": draft["draft_version"],
        "expected_package_fingerprint": flow.package_fingerprint,
        "generation": FIXTURE["generation"], "lifecycle_policy": FIXTURE["lifecycle_policy"],
        "audit_label": "Internal acceptance",
        "audit_reason": "Four actual generated players on a synthetic W30 calendar",
    }
    preview = flow.post(flow.population + "/calendar-adoption/preview", request)
    require(preview["player_count_after"] == 4, "Population review must contain four players")
    adopted = flow.post(flow.population + "/calendar-adoption", {
        "review": request, "expected_initial_world_fingerprint": preview["initial_world_fingerprint"],
    }, status=201)
    require(adopted["state"]["schema_version"] == "initial_world_state.v2", "Population must use v2")
    require(len(adopted["state"]["players"]) == 4, "Adoption changed population size")
    require(adopted["state"]["lifecycle_policy"] == FIXTURE["lifecycle_policy"],
            "Population changed the current Admin Turn Pro policy")
    require(adopted["state"]["initial_turn_pro"] is not None, "Turn Pro evidence is missing")
    flow.population_fingerprint = adopted["fingerprint"]
    proof = flow.get(flow.population + "/save/preview")
    saved = flow.post(flow.population + "/save", {
        "expected_draft_version": proof["draft_version"],
        "expected_initial_world_fingerprint": adopted["fingerprint"],
    }, status=201)
    flow.head = saved["saved_revision"]["revision_id"]
    detail = flow.get(flow.history + "/" + flow.head)
    flow.capture("adopted_saved", detail)
    flow.evidence.report["configuration"].update({
        "generation": FIXTURE["generation"],
        "initial_world_fingerprint": adopted["fingerprint"],
        "initial_turn_pro": adopted["state"]["initial_turn_pro"],
        "opening_professional_count": preview["opening_professional_count"],
        "player_ids": [player["player_id"] for player in adopted["state"]["players"]],
        "lifecycle": detail["payload"]["content"]["player_lifecycle"],
        "saved_payload_schema": detail["payload"].get("schema_version"),
    })


def _health(flow):
    base = flow.admin + "/player-health"
    draft = flow.get(flow.run + "/working-draft")
    request = {
        "command_id": "release-w30-health", "expected_saved_head": flow.head,
        "expected_draft_version": draft["draft_version"],
        "expected_population_fingerprint": flow.population_fingerprint,
        "audit_label": "Internal acceptance", "audit_reason": "Explicit fresh health baseline",
    }
    preview = flow.post(base + "/calendar-initial/preview", request)
    flow.post(base + "/calendar-initial", {
        "review": preview["request"], "expected_health_fingerprint": preview["health_fingerprint"],
    }, status=201)
    proof = flow.get(base + "/save/preview")
    require(proof["can_save"] is True, "Initial health must permit explicit Save")
    saved = flow.post(base + "/save", {
        "expected_draft_version": proof["draft_version"],
        "expected_player_health_fingerprint": proof["health_component_fingerprint"],
    }, status=201)
    flow.head = saved["saved_revision"]["revision_id"]


def prepare(flow):
    for operation in (_empty_run, _world, _population, _health):
        operation(flow)
    flow.evidence.report["configuration"]["source_world_files"] = flow.evidence.report["artifacts"]["source_world_files"]
    reference = flow.capture("configuration", flow.evidence.report["configuration"])
    flow.evidence.report["configuration_sha256"] = reference["sha256"]
