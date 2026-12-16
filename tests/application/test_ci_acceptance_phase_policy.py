"""Draft feedback must stay fast without losing review or manual acceptance."""

from fnmatch import fnmatchcase
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]
GATE = "github.event_name != 'pull_request' || github.event.pull_request.draft == false"

# Dispatch happens before the hybrid selector. Pin each active Python route,
# including callbacks and --serve subprocesses, independently of the YAML.
GROUP = "scripts/admin_saved_group_browser_smoke.py"
HYBRID_RANKING = (
    GROUP,
    "scripts/real_hybrid_progression_browser_checks.py",
    "scripts/real_hybrid_first_ranking_week_browser_checks.py",
    "web/scripts/ciHybridBrowserImpact.mjs",
    "web/scripts/ciHybridBrowserImpact.test.mjs",
    "web/src/api/client.ts",
    "web/package.json",
    "web/package-lock.json",
)
HYBRID_TASK = (*HYBRID_RANKING, "scripts/real_hybrid_full_simulation_task_browser_checks.py")
SERVER_TASKS = "scripts/full_simulation_server_tasks_browser.py"
ADMIN_BROWSER_INPUTS = {
    "prealpha-hybrid-multiround-browser.yml": HYBRID_RANKING,
    "prealpha-hybrid-format-browser.yml": HYBRID_TASK,
    "prealpha-full-sim-real-hybrid-week-browser.yml": HYBRID_TASK,
    "prealpha-full-sim-real-hybrid-second-week-browser.yml": HYBRID_TASK,
    "prealpha-full-sim-same-parent-restart-browser.yml": HYBRID_TASK,
    "prealpha-full-sim-week61-save-boundary-browser.yml": (
        *HYBRID_TASK, "scripts/real_hybrid_season_boundary_browser_checks.py",
    ),
    "prealpha-real-cyclic-tie-browser.yml": (GROUP, "scripts/real_group_cyclic_tie_browser_checks.py"),
    "prealpha-saved-group-edition-browser.yml": (GROUP, "scripts/saved_completed_group_browser_checks.py"),
    "prealpha-saved-player-replay-browser.yml": (
        "scripts/country_records_browser_checks.py",
        "scripts/saved_player_replay_browser_checks.py",
        "scripts/saved_tour_calendar_browser_checks.py",
    ),
    "prealpha-full-simulation-server-tasks-browser.yml": (SERVER_TASKS,),
    "prealpha-full-simulation-boundary-targets-browser.yml": (
        SERVER_TASKS, "scripts/full_simulation_boundary_targets_browser.py",
    ),
    "prealpha-full-simulation-controls-browser.yml": ("scripts/full_simulation_controls_browser.py",),
    "prealpha-large-initial-cohort-browser.yml": (
        "scripts/admin_large_cohort_browser.py", "scripts/admin_world_country_checks.py",
    ),
    "prealpha-selected-append-browser.yml": ("scripts/admin_selected_append_browser.py",),
    "prealpha-week2-ranking-integrity-browser.yml": ("scripts/admin_week2_integrity_browser.py",),
    "prealpha-shell-browser.yml": (
        "web/acceptance/prealpha_shell_browser_smoke.py",
        "web/acceptance/calendar_opening_knockout_browser_check.py",
        "web/acceptance/calendar_standalone_match_browser_check.py",
    ),
}

# Each row names the executable script, fresh database directory, port and
# scenario flags. These jobs use one foreground browser command per step.
BROWSER_RUNS = {
    "hybrid-multiround": (GROUP, "hybrid-multiround-run", 8019, "--hybrid-multiround"),
    "hybrid-format": (GROUP, "hybrid-format-run", 8014, "--hybrid-progression"),
    "full-sim-real-hybrid-week": (GROUP, "full-sim-hybrid-worker-run", 8014, "--hybrid-worker-transition"),
    "full-sim-real-hybrid-second-week": (
        GROUP, "full-sim-hybrid-second-week-run", 8014, "--hybrid-second-week",
    ),
    "full-sim-same-parent-restart": (
        GROUP, "full-sim-same-parent-restart-run", 8014, "--hybrid-same-parent-restart",
    ),
    "full-sim-week61-save-boundary": (
        GROUP, "full-sim-week61-save-boundary-run", 8014, "--hybrid-season-boundary-save",
    ),
    "real-cyclic-tie": (GROUP, "real-cyclic-tie-run", 8014, "--cyclic-tie-browser"),
    "saved-group-edition": (GROUP, "saved-group-run", 8014, "--complete-groups", "--reconstruct-one-group-match"),
    "saved-player-replay": (
        "scripts/admin_first_tournament_smoke.py", "saved-replay-run", 8013,
        "--saved-replay-only", "--saved-replay-fork", "--saved-tour", "--country-records",
    ),
    "full-simulation-server-tasks": (SERVER_TASKS, "full-simulation-server-tasks", 8021),
    "full-simulation-boundary-targets": (
        "scripts/full_simulation_boundary_targets_browser.py", "full-simulation-boundary-targets", 8023,
    ),
    "full-simulation-controls": ("scripts/full_simulation_controls_browser.py", "full-simulation-controls", 8020),
    "large-initial-cohort": ("scripts/admin_large_cohort_browser.py", "large-cohort-run", 8018),
    "selected-append": ("scripts/admin_selected_append_browser.py", "selected-append-run", 8020),
    "week2-ranking-integrity": ("scripts/admin_week2_integrity_browser.py", "week2-integrity-run", 8022),
}


def browser_command(filename):
    url = "--base-url http://127.0.0.1:5173"
    if filename == "prealpha-shell-browser.yml":
        return (
            f"python web/acceptance/prealpha_shell_browser_smoke.py --population-size 64 {url} "
            '--artifacts "$RUNNER_TEMP/prealpha-shell-artifacts"'
        )
    scenario = filename.removeprefix("prealpha-").removesuffix("-browser.yml")
    script, directory, port, *flags = BROWSER_RUNS[scenario]
    return " ".join((
        f'python {script} --acceptance "$RUNNER_TEMP/{directory}" --port {port}',
        *flags, url, '--chromium "$CHROME_BIN"',
    ))


def command_step(step):
    # Compare the complete step, allowing only display names and the existing
    # shell line continuations to vary. Echoes or additional commands must fail.
    result = {k: v for k, v in step.items() if k != "name"}
    if "run" in result:
        result["run"] = result["run"].replace(" \\\n  ", " ").rstrip("\n")
    return result


def assert_browser_environment(scope):
    assert "defaults" not in scope
    variables = scope.get("env", {})
    assert isinstance(variables, dict)
    # Python optimization discards the assertions in the acceptance scripts.
    assert "PYTHONOPTIMIZE" not in variables


def assert_admin_browser_launch(filename, workflow):
    (job,) = workflow["jobs"].values()
    assert_browser_environment(workflow)
    assert_browser_environment(job)
    assert "continue-on-error" not in job
    steps = [command_step(step) for step in job["steps"]]
    expected = {"run": browser_command(filename)}
    launches = [i for i, step in enumerate(steps) if step.get("run") == expected["run"]]
    assert len(launches) == 1, expected
    launch = launches[0]
    selector = "web/scripts/ciHybridBrowserImpact.mjs"
    if selector in ADMIN_BROWSER_INPUTS[filename]:
        impact = {
            "id": "impact",
            "run": "node --test web/scripts/ciHybridBrowserImpact.test.mjs\n"
                   f"node {selector} '.github/workflows/{filename}'",
        }
        assert steps.count(impact) == 1
        assert steps.index(impact) < launch
        expected["if"] = "steps.impact.outputs.run_browser == 'true'"
    assert steps[launch] == expected


def assert_admin_browser_inputs(filename, pull_request):
    # Branch restrictions or a later negative glob could cancel a required path.
    assert set(pull_request) == {"types", "paths"}
    paths = pull_request["paths"]
    assert isinstance(paths, list)
    assert not any(pattern.startswith("!") for pattern in paths)
    required = {
        f".github/workflows/{filename}",
        "scripts/admin_first_tournament_smoke.py",
        *ADMIN_BROWSER_INPUTS[filename],
    }
    assert required <= set(paths)


def acceptance_paths():
    workflows = ROOT / ".github/workflows"
    # Keep a deleted or renamed Admin workflow visible to the policy check.
    expected = {workflows / name for name in ADMIN_BROWSER_INPUTS}
    return sorted(expected.union(workflows.glob("prealpha-*.yml"))) + [
        workflows / "earth-full-stack-acceptance.yml",
        workflows / "saved-revision-branch-review.yml",
    ]


@pytest.mark.parametrize("path", acceptance_paths(), ids=lambda p: p.stem)
def test_review_and_manual_acceptance_are_not_lost_when_drafts_skip_heavy_jobs(path):
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    events = workflow["on"]
    types = set(events["pull_request"].get("types", ["opened", "synchronize", "reopened"]))
    assert {"opened", "synchronize", "reopened"} <= types
    assert "workflow_dispatch" in events
    assert events["pull_request"]["paths"], "Keep the existing change-impact filters"
    if path.name in ADMIN_BROWSER_INPUTS:
        assert_admin_browser_inputs(path.name, events["pull_request"])
        assert_admin_browser_launch(path.name, workflow)
    assert workflow["jobs"]
    for job in workflow["jobs"].values():
        # Cheap read-only audits also run on Drafts. An unconditional job is
        # stronger coverage than the Ready/manual gate, not a missing check.
        assert job.get("if") in (None, GATE)
        if job.get("if") == GATE:
            assert "ready_for_review" in types
        assert job["steps"], "The full acceptance must remain available at review"


def test_fast_feedback_is_not_disabled_for_draft_pull_requests():
    workflow = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
    )
    for job in workflow["jobs"].values():
        assert "draft" not in job.get("if", "")
    config_command = next(
        step['run'] for step in workflow["jobs"]["backend-preflight"]["steps"]
        if step.get('name') == 'Run tournament configuration security regression'
    )
    assert 'tests/domain/test_tournament_config.py' in config_command
    assert "GITHUB_EVENT_NAME=tournament_config_acceptance" in config_command


def test_python312_security_command_always_executes_its_explicit_test_file():
    workflow = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
    )
    commands = [
        step.get("run", "")
        for step in workflow["jobs"]["python312-world-package-security"]["steps"]
    ]
    security_command = next(
        command
        for command in commands
        if "tests/application/test_codeql_security_boundaries.py" in command
    )
    assert "GITHUB_EVENT_NAME=world_package_security_acceptance" in security_command


def test_browser_structure_guard_runs_before_all_critical_partitions():
    workflow = yaml.load(
        (ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader
    )
    jobs = workflow["jobs"]
    steps = jobs["backend-preflight"]["steps"]
    guard = next(step for step in steps
                 if step.get("name") == "Check browser authority structure before long backend tests")
    partitions = jobs["backend-critical-shards"]
    assert "backend-preflight" in partitions["needs"]
    assert guard["if"] == partitions["if"]
    assert "tests/application/test_admin_group_browser_ui_contract.py" in guard["run"]
    assert "GITHUB_EVENT_NAME=browser_authority_structure_acceptance" in guard["run"]
    assert any("tools/run_pr_critical_shard.py" in step.get("run", "") for step in partitions["steps"])
    gate = jobs["backend-tests"]
    assert gate["name"] == "Backend PR critical"
    assert {"backend-preflight", "backend-critical-shards"} <= set(gate["needs"])
    assert gate["env"]["CRITICAL_RESULT"] == "${{ needs.backend-critical-shards.result }}"
    assert 'test "$CRITICAL_RESULT" = success' in gate["steps"][0]["run"]


def test_small_shell_does_not_replace_the_required_large_population_gates():
    workflows = ROOT / ".github/workflows"
    native = yaml.load(
        (workflows / "prealpha-native-tour-browser.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    cases = native["jobs"]["browser"]["strategy"]["matrix"]["include"]
    assert any(case["width"] == "80" and case["players"] == "1000" for case in cases)
    large = (ROOT / "scripts/admin_large_cohort_browser.py").read_text()
    assert "len(set(ids)) == 1000" in large
    shell = (ROOT / "web/acceptance/prealpha_shell_browser_smoke.py").read_text()
    assert "choices=(64, 1000)" in shell
    assert "population_size = args.population_size" in shell


@pytest.mark.parametrize('filename', [
    'prealpha-native-global-slots.yml', 'prealpha-native-groups-global-slots.yml',
])
def test_native_slot_acceptance_sets_collection_override_inside_shell(filename):
    workflow = yaml.load((ROOT / '.github/workflows' / filename).read_text(), Loader=yaml.BaseLoader)
    checked = 0
    for job in workflow['jobs'].values():
        for step in job['steps']:
            command = step.get('run', '')
            if 'python -m pytest tests/' in command:
                # GitHub reserves GITHUB_* defaults; a step env entry cannot
                # override them. The shell must set this for the pytest process.
                assert 'GITHUB_EVENT_NAME=' in command
                assert 'GITHUB_EVENT_NAME' not in step.get('env', {})
                checked += 1
    assert checked > 0


@pytest.mark.parametrize('script', ['player_career', 'season_archive', 'follow_alerts'])
def test_native_reader_scripts_keep_their_real_gate_without_general_backend_selection(script):
    workflows = ROOT / '.github/workflows'
    fast = yaml.load((workflows / 'ci.yml').read_text(), Loader=yaml.BaseLoader)
    detector = next(step['with'] for step in fast['jobs']['changes']['steps'] if step.get('id') == 'filter')
    assert detector['predicate-quantifier'] == 'some-with-excludes'
    filters = yaml.load(detector['filters'], Loader=yaml.BaseLoader)
    path = f'scripts/{script}_browser_acceptance.py'
    for area in ['backend', 'backend_core']:
        assert '!' + path in filters[area]
        # Unknown scripts and actual application/test changes must still select
        # the backend; do not replace a precise exception with a broad glob.
        exclusions = [p[1:] for p in filters[area] if p.startswith('!')]
        for protected in ['scripts/new_native_browser_acceptance.py',
                          'src/beta_engine/application/calendar_tour.py',
                          'tests/api/test_new_native_reader.py']:
            assert any(fnmatchcase(protected, p) for p in filters[area] if not p.startswith('!'))
            assert not any(fnmatchcase(protected, p) for p in exclusions)
    native = yaml.load((workflows / 'claude-native-readers-acceptance.yml').read_text(), Loader=yaml.BaseLoader)
    assert any(fnmatchcase(path, pattern) for pattern in native['on']['pull_request']['paths'])
    assert set(native['on']['pull_request']['types']) == {'opened', 'synchronize', 'reopened', 'ready_for_review'}
    assert 'workflow_dispatch' in native['on']
    assert len(native['jobs']['api']['strategy']['matrix']['case']) == 14
    for job in native['jobs'].values():
        assert job['if'] == GATE
    browser = native['jobs']['browser']
    assert script in browser['strategy']['matrix']['script']
    assert set(browser['strategy']['matrix']['script']) == {
        'saved_draw_readiness', 'player_career', 'season_archive', 'follow_alerts'
    }
    assert any('python "scripts/${SCRIPT}_browser_acceptance.py"' in step.get('run', '')
               for step in browser['steps'])


def test_native_reader_shared_url_and_guard_changes_trigger_actual_acceptance():
    workflow = yaml.load((ROOT / '.github/workflows/claude-native-readers-acceptance.yml').read_text(), Loader=yaml.BaseLoader)
    paths = workflow['on']['pull_request']['paths']
    assert 'web/src/components/readerUrlState.ts' in paths
    assert 'web/src/navigation/AdminTransitionBlocker.tsx' in paths


def test_long_season_clocks_are_separate_from_the_fast_w6_case():
    """`-k 'not w52'` would also select w61/w80; long clocks need their own jobs."""
    workflows = ROOT / '.github/workflows'
    native = yaml.load((workflows / 'claude-native-readers-acceptance.yml').read_text(), Loader=yaml.BaseLoader)
    api_run = next(step['run'] for step in native['jobs']['api']['steps'] if 'case "$CASE"' in step.get('run', ''))
    w6 = api_run.split('seasons_w6)', 1)[1].split(';;', 1)[0]
    assert "test_two_closed_seasons_archive_compare_extend_and_restart[w6]'" in w6
    assert ' -k ' not in api_run
    long_job = native['jobs']['long_seasons']
    assert long_job['if'] == GATE
    # Every long clock must have an executing path: the full suite excludes
    # long_season, so this job must cover all of them.
    from tests.api import test_native_season_archive_wide as wide
    long_ids = {p.id for p in wide.test_two_closed_seasons_archive_compare_extend_and_restart.pytestmark[0].args[1]
                if any(m.name == 'long_season' for m in p.marks)}
    assert long_ids == {'w52', 'w61', 'w80'}
    assert set(long_job['strategy']['matrix']['clock']) == long_ids
    assert int(long_job['timeout-minutes']) <= 360
    long_run = next(step['run'] for step in long_job['steps'] if 'pytest' in step.get('run', ''))
    assert 'unset GITHUB_EVENT_NAME' in long_run
    assert 'test_two_closed_seasons_archive_compare_extend_and_restart[${CLOCK}]' in long_run
    full = yaml.load((workflows / 'full-test-suite.yml').read_text(), Loader=yaml.BaseLoader)
    assert any('-m "not long_season"' in step.get('run', '') for step in full['jobs']['backend-full']['steps'])
