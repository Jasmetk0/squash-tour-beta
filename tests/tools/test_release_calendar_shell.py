"""Synthetic negative controls for the dedicated Shell job. No fixture awards a PASS."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

import pytest

from tests.tools.test_calendar_acceptance import completed_components, make_composition
from tools import release_calendar_shell as shell
from tools.release_calendar_checks import PNG_SIGNATURE, SQLITE_SIGNATURE
from tools.release_calendar_plan import COMPONENTS, ROW_COMPONENTS, build_argv
from tools.release_calendar_shell_checks import (
    IMAGES, KNOCKOUT, NAVIGATION, check_completion, check_inventory, check_services,
)
from tools.release_calendar_shell_state import _forks, _health, player_ids, revision_ids
from tools.release_evidence import ROOT
from tools.run_internal_acceptance import load_catalog

pytestmark = pytest.mark.pr_critical

ID = "shell-1000-browser"
POPULATION = "custom_calendar_population_adopt_save_reload"
MATCH = "calendar_native_match_save_replay"
KNOCKOUT_RESULT = "calendar_native_four_player_knockout"


def test_shell_requires_explicit_checkpoint_scale_in_exactly_one_job():
    workflow = (ROOT / ".github/workflows/calendar-internal-acceptance.yml").read_text()
    assert workflow.splitlines().count("          - " + ID) == 1
    assert ROW_COMPONENTS["shell_1000"] == (ID,)
    row = next(r for r in load_catalog()["scenarios"] if r["id"] == "shell_1000")
    assert row["default_status"] == "pending" and row["argv_templates"][0][6] == ID
    assert COMPONENTS[ID]["configuration"]["players"] == 1000
    assert build_argv(ID, "python", Path("result")) == [
        "python", "web/acceptance/prealpha_shell_browser_smoke.py",
        "--population-size", "1000", "--base-url", "http://127.0.0.1:5173",
        "--api-url", "http://127.0.0.1:8001", "--artifacts", str(Path("result/browser")),
    ]


def test_other_large_population_evidence_cannot_cover_shell_failure(tmp_path, monkeypatch):
    run = make_composition(tmp_path, monkeypatch)
    completed_components(run)
    run.report["component_results"][ID] = {"status": "failed", "reason": "Shell failed"}
    run.calendar_rows()
    assert run.rows["shell_1000"]["status"] == "failed"
    assert run.rows["w80"]["status"] == "passed"
    assert run.rows["manual_pair_browser"]["status"] == "blocked"
    assert run.finish() == 1
    result = json.loads((run.output / "result.json").read_text())
    assert result["release_approved"] is False
    assert result["gate"]["release_approved"] is False
    assert result["gate"]["evidence_status"] == "incomplete"


def test_services_use_disposable_root_bound_to_execution():
    report = {"execution_root": "/test", "python_executable": "/venv/python"}
    data = {"directory": "/test/shell-1", "pids": {"api": 10, "web": 11},
            "VITE_API_BASE_URL": shell.API, "argv": shell.service_argv("/venv/python", "/test/shell-1")}
    check_services(data, report)
    data["argv"]["api"][3] = "/different"
    with pytest.raises(ValueError, match="argv"):
        check_services(data, report)
    data["directory"] = "/outside/shell-1"
    with pytest.raises(ValueError, match="root"):
        check_services(data, report)


def test_failed_start_still_retains_sqlite_and_closes_services(tmp_path, monkeypatch):
    stopped = []

    def interrupted(stack, directory, commands):
        stack.callback(stopped.append, "api")
        (Path(commands["api"][3]) / "browser.sqlite").write_bytes(b"partial")
        raise RuntimeError("startup failure")

    monkeypatch.setattr(shell, "_start_services", interrupted)
    with pytest.raises(RuntimeError, match="startup failure"):
        with shell.shell_services(tmp_path):
            pytest.fail("No browser without both services")
    assert stopped == ["api"]
    assert (tmp_path / "browser/browser.sqlite").read_bytes() == b"partial"
    assert list(tmp_path.iterdir()) == [tmp_path / "browser"]


def test_exact_declared_inventory_includes_all_screenshots_and_rejects_failure(tmp_path):
    browser = tmp_path / "browser"
    browser.mkdir()
    assert len(set(IMAGES)) == 19
    for name in IMAGES:
        (browser / name).write_bytes(PNG_SIGNATURE)
    (browser / "browser.sqlite").write_bytes(SQLITE_SIGNATURE)
    for name in ("api.log", "web.log", "services.json", "evidence.json"):
        (browser / name).touch()
    files = {"browser/" + path.name: {} for path in browser.iterdir()}
    check_inventory(tmp_path, files)
    (browser / "failure.png").touch()
    with pytest.raises(ValueError, match="inventory"):
        check_inventory(tmp_path, files)
    (browser / "failure.png").unlink()
    (browser / IMAGES[-1]).unlink()
    with pytest.raises(ValueError, match="inventory"):
        check_inventory(tmp_path, files)


def population_fixture():
    return {
        "custom_calendar_creation": dict(
            run_id="run", saved_calendar=shell.CLOCK, preview_did_not_create_run=True,
            edits_require_new_preview=True, saved_revision_verified=True, sporting_execution_claimed=False),
        "custom_calendar_player_preview": dict(
            player_count=1000, weeks_per_year=52, preview_only=True, saved_revision_unchanged=True,
            paging_and_stale_reset=True),
        POPULATION: dict(
            player_count=1000, saved_inventory_total=1000, weeks_per_year=52,
            manual_save_verified=True, reload_exact=True, population_only=True,
            adoption_did_not_save=True, saved_revision_id="population"),
        "custom_calendar_initial_health": dict(
            players=1000, manual_save=True, reload_exact=True, injury_history_created=False,
            saved_revision_id="health"),
        "custom_calendar_health_edit": dict(
            manual_save=True, reload_exact=True, preview_did_not_write=True,
            confirmation_did_not_save=True, saved_revision_id="edited"),
        "custom_calendar_horizon_extension": dict(
            reviewed_all_branches=True, explicit_confirm_and_save=True, added_weeks=104,
            preserved_initial_population=1000, old_saved_revision_byte_identical=True,
            old_health_records_preserved=True, original_calendar_provenance=shell.CLOCK,
            reload_run_seasons=5, cs_en_admin_flow=True, simulation_started=False,
            new_saved_head="extension"),
    }


def shell_fixture():
    return {
        **population_fixture(), **dict.fromkeys(NAVIGATION, True),
        "browser_errors": [], "labs_without_run": 3, "language_persisted": "en",
        "run_home_canonical_segments": [50, 61],
        MATCH: dict(
            run_id="run", branch_id="exhibition", forked_from_population_revision="population",
            new_saved_revision="match", actual_match_engine=True, manual_save=True,
            cold_browser_reload=True, cs_en_browser=True, original_branch_head_intact=True,
            weeks_per_year=52, season_count=5, deterministic_replay=True, rally_count=40),
        KNOCKOUT_RESULT: dict(
            **dict.fromkeys(KNOCKOUT, True), actual_match_engine_matches=3,
            population_sporting_checkpoint_count=1000, continued_actual_match_count=2,
            forked_from_saved_health_revision="extension", saved_revision="knockout",
            prepared_awards_manual_second_save="points", extended_scored_saved_head="extended_points"),
    }


def completion(data):
    return "PREALPHA_SHELL_BROWSER_PASSED " + json.dumps(data) + "\n"


@pytest.mark.parametrize("section,key,value", [
    ("custom_calendar_player_preview", "player_count", 64),
    (POPULATION, "saved_inventory_total", 64),
    ("custom_calendar_initial_health", "players", 64),
    ("custom_calendar_horizon_extension", "preserved_initial_population", 64),
    (MATCH, "manual_save", 1),
    (MATCH, "forked_from_population_revision", "edited"),
    (MATCH, "deterministic_replay", False),
    (KNOCKOUT_RESULT, "population_sporting_checkpoint_count", 64),
    (KNOCKOUT_RESULT, "continued_actual_match_count", 1),
    (KNOCKOUT_RESULT, "points_unpublished", False),
    (KNOCKOUT_RESULT, "signed_as_of_scoreboard", False),
    (KNOCKOUT_RESULT, "week_two_actual_match_saved_reloaded_exact_replay", False),
])
def test_log_agreement_alone_cannot_cover_missing_shell_proof(section, key, value):
    data = shell_fixture()
    check_completion(data, completion(data))
    data[section][key] = value
    with pytest.raises(ValueError, match=key):
        check_completion(data, completion(data))


def test_completion_is_unique_and_matches_retained_evidence():
    data = shell_fixture()
    log = completion(data)
    for invalid in ("", log + log):
        with pytest.raises(ValueError, match="completion"):
            check_completion(data, invalid)
    data["labs_without_run"] = 2
    with pytest.raises(ValueError, match="stdout"):
        check_completion(data, log)


def test_full_size_still_requires_the_same_distinct_players():
    rows = [{"player_id": str(i), "records": []} for i in range(1000)]
    ids = player_ids(rows)
    health = {"player_health_state": {"state": {"players": rows}}}
    _health(health, ids, [])
    rows[-1]["player_id"] = "stranger"
    with pytest.raises(ValueError, match="population"):
        _health(health, ids, [])
    rows[-1]["player_id"] = "0"
    with pytest.raises(ValueError, match="identities"):
        player_ids(rows)


def sporting_forks(db):
    db.execute("CREATE TABLE branch_saved_revisions(run_id, revision_id, branch_id, parent_revision_id)")
    db.execute("CREATE TABLE run_branches(run_id, branch_id, forked_from_branch_id, "
               "forked_from_saved_revision_id, saved_head_revision_id)")
    for branch, start, chain in [
        ("source", None, ["population", "health", "edited", "extension", "source_end"]),
        ("exhibition", "population", ["match", "match_end"]),
        ("bracket", "extension", ["knockout", "points", "extended_points", "first", "week2", "last"]),
    ]:
        db.execute("INSERT INTO run_branches VALUES ('run', ?, ?, ?, ?)",
                   (branch, "source" if start else None, start, chain[-1]))
        for prev, current in zip([start, *chain[:-1]], chain, strict=True):
            db.execute("INSERT INTO branch_saved_revisions VALUES ('run', ?, ?, ?)",
                       (current, branch, prev))


@pytest.mark.parametrize("mutation", [
    "UPDATE run_branches SET forked_from_saved_revision_id='health' WHERE branch_id='exhibition'",
    "UPDATE branch_saved_revisions SET run_id='other' WHERE revision_id='match'",
    "UPDATE branch_saved_revisions SET parent_revision_id='health' WHERE revision_id='extension'",
    "UPDATE branch_saved_revisions SET parent_revision_id='points' WHERE revision_id='first'",
])
def test_similar_saves_from_other_runs_or_forks_cannot_substitute(mutation):
    data = shell_fixture()
    refs = revision_ids(data)
    with closing(sqlite3.connect(":memory:")) as db:
        sporting_forks(db)
        assert _forks(db, "run", refs, data[MATCH]) == ("week2", "last")
        db.execute(mutation)
        with pytest.raises(ValueError):
            _forks(db, "run", refs, data[MATCH])
