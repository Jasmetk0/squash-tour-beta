"""Check Fast CI dependencies, change selection and publication on current PRs."""

from __future__ import annotations

import json
import os
import runpy
import subprocess
from fnmatch import fnmatchcase
from pathlib import Path

import pytest
import yaml

from tools.verify_critical_matrix import (
    WITNESS,
    Proof,
)

ROOT = Path(__file__).resolve().parents[2]
JOBS = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
GATE = JOBS["backend-tests"]
HEAD = "a" * 40
PROOF = Proof("b" * 40, "c" * 40, 2, "d" * 64)


def step(job, **match):
    return next(s for s in JOBS[job]["steps"] if all(s.get(k) == v for k, v in match.items()))


def test_preflight_execution_and_aggregation_bind_the_same_event():
    for job, action in (("backend-preflight", "critical-plan"), ("backend-critical-shards", "critical-tests")):
        invocation = step(job, id=action)
        assert invocation["env"]["TEST_TELEMETRY_PR_HEAD"] == "${{ github.event.pull_request.head.sha }}"
        assert invocation["env"]["TEST_TELEMETRY_PR_BASE"] == "${{ github.event.pull_request.base.sha }}"
        assert any("tools/check_fast_ci_python_lock.py" in s.get("run", "") for s in JOBS[job]["steps"])
    audit = step("backend-preflight", id="critical-plan")["run"]
    assert "--audit-only" in audit
    shards = JOBS["backend-critical-shards"]["steps"]
    reference = step("backend-critical-shards", name="Download the same-run critical collection for early host qualification")
    execution = step("backend-critical-shards", id="critical-tests")
    assert shards.index(reference) < shards.index(execution)
    assert reference["uses"] == "actions/download-artifact@d3f86a106a0bac45b974a628896c90dbdf5c8093"
    assert reference["with"] == {
        "pattern": "pytest-collection-attempt-*", "path": "${{ runner.temp }}/critical-reference",
        "merge-multiple": "false",
    }
    assert not any(key in reference for key in ("if", "continue-on-error"))
    assert '--collection-reference "$RUNNER_TEMP/critical-reference"' in execution["run"]
    final = step("backend-tests", name="Verify the exact critical node IDs and completed phases")["run"]
    for script in (audit, final):
        assert '--checkout "$GITHUB_SHA"' in script
        assert '--attempt "$GITHUB_RUN_ATTEMPT"' in script
        assert "--head" in script and "--base" in script
    assert '--partitions "$PARTITIONS"' in final
    assert '--github-output "$GITHUB_OUTPUT"' in final
    assert step("backend-tests", id="verify-matrix")["run"] == final
    assert GATE["outputs"] == {
        "matrix_receipt": "${{ steps.verify-matrix.outputs.matrix_receipt }}",
        "artifact_id": "${{ steps.publish-matrix.outputs.artifact-id }}",
        "artifact_digest": "${{ steps.publish-matrix.outputs.artifact-digest }}",
    }
    publish = step("backend-tests", id="publish-matrix")
    assert publish["uses"].startswith("actions/upload-artifact@")
    assert publish["with"]["if-no-files-found"] == "error"
    assert publish["with"]["path"] == "${{ runner.temp }}/matrix/results.json"
    assert GATE["steps"].index(step("backend-tests", id="verify-matrix")) < GATE["steps"].index(publish)
    sparse = next(s["with"]["sparse-checkout"] for s in GATE["steps"] if "sparse-checkout" in s.get("with", {}))
    assert WITNESS.relative_to(ROOT).as_posix() in sparse.splitlines()
    assert "needs.changes.result != 'success'" in GATE["if"]


@pytest.mark.parametrize("flag", ["", "null", "True", "unknown", "1"])
def test_malformed_critical_flag_cannot_be_a_successful_skip(flag):
    result = subprocess.run(
        ["bash", "-e", "-c", GATE["steps"][0]["run"]],
        check=False,
        env={"PREFLIGHT_RESULT": "success", "FOCUSED_RESULT": "skipped",
             "CRITICAL_NEEDED": flag, "CRITICAL_RESULT": "skipped"},
    )
    assert result.returncode != 0


def resolve(tmp_path, filters, count):
    command = step("changes", id="scope")["run"]
    out = tmp_path / "outputs"
    result = subprocess.run(
        ["bash", "-e", "-c", command],
        check=False,
        env={"PATH": os.environ["PATH"], "FILTER_OUTPUTS": json.dumps(filters),
             "GITHUB_OUTPUT": str(out), "GITHUB_SHA": PROOF.checkout, "CHANGED_FILES": count},
        text=True, capture_output=True,
    )
    if result.returncode:
        assert not out.exists()
        return None
    return dict(line.split("=") for line in out.read_text().splitlines())


def affected_count(paths, patterns):
    includes = [p for p in patterns if not p.startswith("!")]
    excludes = [p[1:] for p in patterns if p.startswith("!")]
    return sum(matches(path, includes) and not matches(path, excludes) for path in paths)


def matches(path, patterns):
    return any(fnmatchcase(path, pattern) for pattern in patterns)


def filters_for(*paths):
    # Exercise the simple globs used here. The pinned action runs on GitHub.
    rules = yaml.load(step("changes", id="filter")["with"]["filters"], Loader=yaml.BaseLoader)
    flags = {}
    for key, patterns in rules.items():
        selected = affected_count(paths, patterns)
        flags[key] = "true" if selected else "false"
        flags[f"{key}_count"] = str(selected)
    return flags


@pytest.mark.parametrize("path", [
    "pyproject.toml", ".github/requirements/fast-ci-linux.lock.txt", "tools/check_fast_ci_python_lock.py",
    "tools/saved_v2_impact.py", "tools/critical_costs.py", "tools/verify_critical_matrix.py",
    "tools/fast_ci_critical_witness.json",
    "docs/testing/GEN2_PORTABLE_MATCH_RNG_V3_20261225.json",
    "docs/testing/GEN2_PORTABLE_MATCH_RNG_V3_EDGES_20261225.json",
    "docs/testing/GEN2_PORTABLE_MATCH_RNG_V3_PAIRED_20261225.json",
    "docs/testing/GEN2_RNG_V3_LOCAL_20261225.json",
    "docs/testing/GEN2_SPORT_MATH_V3_20261225.json",
    "docs/testing/results/gen2_rng_v3_2462.json",
    ".codescene/custom-quality-gates.json",
    "docs/testing/results/gen2_p0_2478_quality/2478-codescene-unscored-delta.json",
    "docs/testing/results/gen2_p0_2478_quality/2478-codescene-unscored-review.json",
    "docs/testing/results/gen2_p0_2478_quality/codescene-unscored-paths.csv",
    "docs/testing/results/gen2_p0_2478_quality/fdbda8dc-quality-review.csv",
    "docs/testing/results/gen2_p0_2478_quality/fdbda8dc-vs-buuk.json",
    "docs/testing/results/gen2_p0_2478_quality/gen2-quality-github-ruleset.proposed.json",
    "docs/testing/results/gen2_p0_2478_quality/p0-2478-prior-linux-incomplete-22.txt",
    "docs/testing/results/gen2_p0_2478_quality/p0-2478-required-358.txt",
    "docs/testing/results/gen2_p0_2478_quality/p0-quality-dispositions.csv",
    "tools/pytest_telemetry.py", "tools/tests/test_audit_earth_packages.py", "tools/audit_earth_packages.py",
    ".github/workflows/ci.yml", "tests/conftest.py", "tests/api/support.py", "tests/api/test_changed.py",
    ".gitignore",
    "src/beta_engine/unknown.py", "pytest.ini", "pytest.toml", "config/reference_packages/input.json",
    "tools/suite_inventory/evidence.py", "tools/audit_fax_native_playability.py",
    "tools/audit_native_signed_seasons.py", ".github/workflows/saved-v2-acceptance.yml",
    ".github/workflows/claude-native-readers-acceptance.yml", "scripts/admin_first_tournament_smoke.py",
    "scripts/admin_large_cohort_browser.py", "scripts/admin_world_country_checks.py", "web/package-lock.json",
    "web/acceptance/prealpha_shell_browser_smoke.py", "tests/application/test_earth_seed_progress.py",
    "web/scripts/ci_frontend_changed.py",
    ".github/actions/verify-browser-merge/action.yml",
])
def test_mixed_and_single_backend_changes_keep_all_critical_cases(path):
    for paths in ((path,), (path, "config/earth_research/input.json", "docs/note.md")):
        flags = filters_for(*paths)
        assert flags["backend"] == flags["backend_core"] == "true"
        assert int(flags["backend_count"]) + int(flags["outside_critical_count"]) == len(paths)


@pytest.mark.parametrize("path", ["docs/notes.md", "config/earth_research/input.json", "src/engine.py"])
def test_checked_filter_outputs_preserve_docs_focused_and_critical_paths(tmp_path, path):
    flags = filters_for(path)
    assert flags["backend_core"] == flags["backend"]
    assert flags["backend"] == ("false" if path == "docs/notes.md" else "true")
    result = resolve(tmp_path, flags, "1")
    assert result == {
        **{key: flags[key] for key in JOBS["changes"]["outputs"] if key not in {"paths_complete", "paths_classified"}},
        "paths_complete": "true",
        "paths_classified": "true",
    }


@pytest.mark.parametrize("paths, expected", [
    (("docs/one.md", "docs/notes/two.md"), "true"),
    (("docs/one.md", "research/notes.csv"), "false"),
    (("docs/one.md", "scripts/saved_tour_calendar_browser_checks.py"), "false"),
    (("docs/one.md", "src/beta_engine/engine.py"), "false"),
])
def test_docs_only_requires_every_reported_file_to_be_documentation(tmp_path, paths, expected):
    scope = resolve(tmp_path, filters_for(*paths), str(len(paths)))
    assert scope["docs_only"] == expected


@pytest.mark.parametrize("path", [
    "docs/diagnostics/test_suite22_overnight/fifa_fixtures/checks.py",
    "docs/diagnostics/input.json",
    "docs/testing/GEN2_RNG_V3_UNREVIEWED.json",
    ".codescene/unreviewed.json",
    "docs/testing/results/gen2_p0_2478_quality/unreviewed.json",
])
def test_unowned_docs_executable_and_data_trigger_broad_coverage(tmp_path, path):
    scope = resolve(tmp_path, filters_for(path), "1")
    assert scope["backend"] == scope["backend_core"] == scope["frontend"] == "true"
    assert scope["docs_only"] == "false"
    assert scope["paths_complete"] == "true"
    assert scope["paths_classified"] == "false"


def test_viewer_manual_qa_doc_selects_frontend(tmp_path):
    scope = resolve(tmp_path, filters_for("docs/viewer_phase_1_manual_qa.md"), "1")
    assert scope["frontend"] == "true"
    assert scope["backend"] == "false"


def test_earth_keeps_explicit_validation_alongside_other_critical_consumers():
    focused = step("backend-preflight", name="Run focused Earth-data validation")
    assert focused["if"] == "needs.changes.outputs.earth_data == 'true'"
    assert "GITHUB_EVENT_NAME=earth_validation" in focused["run"]
    assert "tests/application/test_earth_seed_progress.py" in focused["run"]
    for path in ("tests/application/test_earth_seed_progress.py", "config/earth_research/atp_earth.json"):
        flags = filters_for(path)
        assert flags["earth_data"] == flags["backend_core"] == "true"


OWNERS = {
    "full_simulation_boundary_targets_browser": "prealpha-full-simulation-boundary-targets-browser",
    "saved_player_replay_browser_checks": "prealpha-saved-player-replay-browser",
    "saved_tour_calendar_browser_checks": "prealpha-saved-player-replay-browser",
    "edition_entry_timing_browser": "edition-entry-timing",
    "player_career_browser_acceptance": "claude-native-readers-acceptance",
    "season_archive_browser_acceptance": "claude-native-readers-acceptance",
    "follow_alerts_browser_acceptance": "claude-native-readers-acceptance",
}


def check_browser_owner(name, owner):
    path = f"scripts/{name}.py"
    workflow = yaml.load((ROOT / ".github/workflows" / f"{owner}.yml").read_text(), Loader=yaml.BaseLoader)
    assert "workflow_dispatch" in workflow["on"]
    assert any(fnmatchcase(path, p) for p in workflow["on"]["pull_request"]["paths"])
    assert_browser_command(workflow, owner, name, path)


def assert_browser_command(workflow, owner, name, path):
    commands = "\n".join(s.get("run", "") for job in workflow["jobs"].values() for s in job["steps"])
    if owner == "prealpha-saved-player-replay-browser":
        assert "python scripts/admin_first_tournament_smoke.py" in commands and "--saved-tour" in commands
        assert f"from {name} import" in (ROOT / "scripts/admin_first_tournament_smoke.py").read_text()
    elif owner == "claude-native-readers-acceptance":
        assert name.removesuffix("_browser_acceptance") in workflow["jobs"]["browser"]["strategy"]["matrix"]["script"]
        assert "scripts/${SCRIPT}_browser_acceptance.py" in commands
    else:
        assert f"python {path}" in commands


def test_every_exception_retains_its_dedicated_browser_gate():
    rules = yaml.load(step("changes", id="filter")["with"]["filters"], Loader=yaml.BaseLoader)
    exclusions = {p[1:] for p in rules["backend_core"] if p.startswith("!")}
    assert exclusions == {f"scripts/{name}.py" for name in OWNERS}
    for name, owner in OWNERS.items():
        check_browser_owner(name, owner)


@pytest.mark.parametrize("path", ["web/package.json", "web/src/main.ts", *(f"scripts/{key}.py" for key in OWNERS)])
def test_reviewed_noncritical_paths_do_not_trigger_unrelated_backend_jobs(tmp_path, path):
    flags = filters_for(path, "docs/note.md")
    result = resolve(tmp_path, flags, "2")
    assert result["backend"] == result["backend_core"] == "false"


@pytest.mark.parametrize("paths, count", [
    (["docs/only.md"], "2"),  # partial API response
    (["docs/new.md", "docs/old.md"], "1"),  # rename expanded to both paths
    (["unknown/helper.py"], "1"),
    (["unknown/helper.py", "docs/new.md"], "2"),
    (["unknown/helper.py", "config/earth_research/day.json"], "2"),
])
def test_unaccounted_changes_expand_the_matrix(tmp_path, paths, count):
    result = resolve(tmp_path, filters_for(*paths), count)
    assert result["backend"] == result["backend_core"] == result["frontend"] == "true"
    assert result["paths_classified"] == "false"


@pytest.mark.parametrize("change", [
    {"all_paths_count": None}, {"all_paths_count": "0"}, {"all_paths": "false"},
    {"outside_critical_count": "0"}, {"outside_critical": "false"},
])
def test_all_false_or_incomplete_witness_never_suppresses_the_matrix(tmp_path, change):
    flags = {**filters_for("docs/demo.md"), **change, "docs_only": "false", "docs_only_count": "0"}
    assert resolve(tmp_path, flags, "1")["backend_core"] == "true"


@pytest.mark.parametrize("change", [
    {"backend_core": "null"}, {"backend": ""}, {"backend_core": "false"},
    {"backend_count": "0"}, {"backend_core_count": "2"}, {"frontend_count": None},
])
def test_failed_selector_cannot_publish_outputs(tmp_path, change):
    assert resolve(tmp_path, {**filters_for("pyproject.toml"), **change}, "1") is None


@pytest.mark.parametrize("count", ["", "?", "0", "3001"])
def test_unbounded_file_lists_expand_fast_ci(tmp_path, count):
    scope = resolve(tmp_path, filters_for("docs/notes.md"), count)
    assert scope["backend"] == scope["backend_core"] == scope["frontend"] == "true"
    assert scope["docs_only"] == "false"


def live_pair(row):
    state, ref, head, pr_base, base, valid = row
    return pytest.param((state, ref, head, pr_base, base), valid, id="-".join(map(str, row)))


def execute_freshness(command, pair):
    state, ref, head, pr_base, base = pair
    fake = """
gh() {
  test "$STATE" != "unavailable" || return 1
  case "$2" in
    repos/test/project/pulls/42) printf '%s\t%s\t%s\t%s\n' "$STATE" "$REF" "$PR_BASE" "$CURRENT_HEAD" ;;
    repos/test/project/git/ref/heads/buuk) echo "$CURRENT_BASE" ;;
    *) return 1 ;;
  esac
}
"""
    return subprocess.run(
        ["bash", "-eo", "pipefail", "-c", fake + command],
        check=False,
        env={"STATE": state, "REF": ref, "CURRENT_HEAD": head, "PR_BASE": pr_base, "CURRENT_BASE": base,
             "PR_NUMBER": "42", "GITHUB_REPOSITORY": "test/project", "GITHUB_BASE_REF": "buuk",
             "HEAD_SHA": HEAD, "BASE_SHA": PROOF.base},
    ).returncode


@pytest.mark.parametrize("pair, valid", [live_pair(row) for row in (
    ("open", "buuk", HEAD, PROOF.base, PROOF.base, True),
    ("open", "buuk", HEAD, PROOF.base, PROOF.checkout, False),
    ("open", "buuk", HEAD, PROOF.checkout, PROOF.base, False),
    ("open", "buuk", PROOF.checkout, PROOF.base, PROOF.base, False),
    ("open", "other", HEAD, PROOF.base, PROOF.base, False),
    ("closed", "buuk", HEAD, PROOF.base, PROOF.base, False),
    ("unavailable", "buuk", HEAD, PROOF.base, PROOF.base, False),
)])
def test_stale_pair_or_lookup_failure_prevents_publication(pair, valid):
    freshness = step("backend-tests", name="Require this PR head and the live base before publishing")
    changes = JOBS["changes"]["steps"]
    assert changes.index(step("changes", id="filter")) < changes.index(freshness) < changes.index(step("changes", id="scope"))
    assert GATE["steps"].index(freshness) < GATE["steps"].index(step("backend-tests", name="Publish per-case outcomes"))
    assert GATE["permissions"] == {"contents": "read", "pull-requests": "read"}
    assert (execute_freshness(freshness["run"], pair) == 0) is valid


_BACKEND = ("backend-preflight", "focused-backend-contracts", "backend-critical-shards", "backend-tests")
_WEB = ("frontend-checks",)
_SECURITY = ("python312-world-package-security",)

# Paths, not imported product code/artifacts, from the exact published leaves.
_OVERNIGHT_INDEX = "docs/testing/GEN2_OVERNIGHT_COORDINATOR_INDEX_20261218.md"  # f2b3c1e
_OVERNIGHT_CORE = (  # 5b58ec53: these tests' explicit execution is separate from route selection
    _OVERNIGHT_INDEX,
    "tests/api/test_gen2_native_qmain_mixed.py",
    "tests/api/test_gen2_native_qmain_slot_save_recovery.py",
    "tests/experiment_gen2/test_native_qmain_inputs.py",
)
_OVERNIGHT_PILOT_WEB = (
    "web/scripts/gen2-action-inspection-pilot-browser.mjs",
    "web/src/pages/gen2/ManagedGen2Pages.test.tsx",
    "web/src/pages/gen2/ManagedGen2Pages.tsx",
    "web/src/pages/gen2/ManagedTourInspectionReadOnly.test.tsx",
    "web/src/pages/gen2/ManagedTourInspectionReadOnly.tsx",
)
_OVERNIGHT_PILOT = (  # 5888676b: the Chromium driver is optional, not a delegated workflow
    "docs/GEN2_MANAGED_ACTION_INSPECTION.md",
    "tests/api/test_gen2_managed_action_projection.py",
    *_OVERNIGHT_PILOT_WEB,
)
_OVERNIGHT_EVIDENCE = (  # 152287ef: JSON is outside both reviewed Markdown and backend
    "docs/testing/FAST_CI_REAL_PARTITION_COHORT.json",
    "docs/testing/FAST_CI_REAL_PARTITION_COHORT.md",
    "tools/prove_fast_ci_real_partition_cohort.py",
)


@pytest.mark.parametrize("name, paths, reported, expected", [
    ("backend", ("src/beta_engine/engine.py",), 1, _BACKEND),
    ("frontend", ("web/src/App.tsx",), 1, _WEB),
    ("mixed", ("src/beta_engine/engine.py", "web/src/App.tsx"), 2, _BACKEND + _WEB),
    ("managed-admin", ("src/beta_engine/api/gen2_managed_admin.py",
                       "tests/api/test_gen2_managed_admin.py",
                       "web/src/pages/gen2/ManagedGen2Pages.tsx",
                       "web/scripts/gen2-managed-browser.mjs",
                       "docs/testing/GEN2_MANAGED_ADMIN.md"), 5, _BACKEND + _WEB),
    ("managed-viewer-web", ("web/src/pages/gen2/ManagedViewerEntries.tsx",), 1, _WEB),
    ("managed-viewer-api", ("src/beta_engine/api/gen2_managed_viewer.py",), 1, _BACKEND),
    ("managed-gen2-history-and-drafts", ("src/beta_engine/api/gen2_managed_history.py",
                                   "src/beta_engine/experiment_gen2/edition_drafts.py",
                                   "tests/api/test_gen2_managed_drafts_browser.py",
                                   "web/src/pages/gen2/ManagedEditionDrafts.tsx",
                                   "web/scripts/gen2-managed-drafts-browser.mjs"), 5, _BACKEND + _WEB),
    ("security-mixed", ("config/world_packages/fax/profile.json", "pyproject.toml"), 2,
     _BACKEND + _WEB + _SECURITY),
    ("docs", ("docs/note.md", "README.md"), 2, ("docs-only-check",)),
    ("frontend-input-doc", ("docs/viewer_phase_1_manual_qa.md",), 1, _WEB),
    ("delegated-browser", ("scripts/saved_tour_calendar_browser_checks.py",), 1, ()),
    ("delegated-mixed", ("scripts/saved_tour_calendar_browser_checks.py", "src/beta_engine/engine.py"), 2, _BACKEND),
    ("incomplete-list", ("docs/note.md",), 2, _BACKEND + _WEB + _SECURITY),
    ("overnight-index-docs", (_OVERNIGHT_INDEX,), 1, ("docs-only-check",)),
    ("overnight-core-tests", _OVERNIGHT_CORE, len(_OVERNIGHT_CORE), _BACKEND),
    ("overnight-pilot-web-only", _OVERNIGHT_PILOT_WEB, len(_OVERNIGHT_PILOT_WEB), _WEB),
    ("overnight-pilot-mixed", _OVERNIGHT_PILOT, len(_OVERNIGHT_PILOT), _BACKEND + _WEB),
], ids=lambda value: value if isinstance(value, str) else None)
def test_candidate_acceptance_from_path_classification_to_final_freshness(tmp_path, name, paths, reported, expected):
    # Execute both actual YAML scripts. Local fixtures substitute pinned
    # paths-filter, scheduler results and read-only GitHub lookups, not validators.
    from tests.tools.test_fast_ci_preflight_wiring import FINAL_ID, FAST_CI_IDS, attach_receipts, run_final

    scope = resolve(tmp_path, filters_for(*paths), str(reported))
    assert scope is not None, name
    jobs = {key: {"result": "success" if key in expected else "skipped", "outputs": {}} for key in FAST_CI_IDS}
    jobs["changes"] = {"result": "success", "outputs": scope}
    ci = {"jobs": JOBS}
    proc = run_final(ci, attach_receipts(jobs))
    from tests.tools.test_fast_ci_preflight_wiring import BROWSER_CASES, browser_mock, owned_job, owned_run

    delegated = name.startswith("delegated-")
    managed_viewer = name in ("managed-admin", "managed-viewer-web", "managed-viewer-api")
    expected_flags = {"browser_replay"} if delegated else {"browser_managed_viewer"} if managed_viewer else set()
    assert {key for key in BROWSER_CASES if scope[key] == "true"} == expected_flags
    should_certify = bool(expected) and name != "incomplete-list" and not expected_flags
    assert (proc.returncode == 0) is should_certify, proc.stderr
    if expected_flags:
        flag, = expected_flags
        workflow, *_ = BROWSER_CASES[flag]
        proof = browser_mock(workflow, [owned_run(workflow)], [owned_job(flag)])
        assert run_final(ci, jobs, browser=proof).returncode == 0
    if should_certify or expected_flags:
        fresh = JOBS[FINAL_ID]["steps"][1]["run"]
        assert execute_freshness(fresh, ("open", "buuk", HEAD, PROOF.base, PROOF.base)) == 0
        assert execute_freshness(fresh, ("open", "buuk", HEAD, PROOF.base, PROOF.checkout)) != 0


@pytest.mark.parametrize(("paths", "targets", "full"), [
    (_OVERNIGHT_PILOT, (
        "src/pages/gen2/ManagedGen2Pages.test.tsx",
        "src/pages/gen2/ManagedTourInspectionReadOnly.test.tsx",
    ), True),
    (_OVERNIGHT_EVIDENCE, (), False),
], ids=("read-only-pilot", "unclassified-evidence"))
def test_overnight_frontend_selector_uses_the_exact_paths(tmp_path, monkeypatch, paths, targets, full):
    # Prove real Git selection and materialization with synthetic file contents.
    # No npm install, browser driver, checkout of a pilot branch, or application test.
    selector = runpy.run_path(str(ROOT / "web/scripts/ci_frontend_changed.py"))

    def git(*args):
        return subprocess.check_output(["git", "-C", str(tmp_path), *args], text=True).strip()

    def write(path):
        dest = tmp_path / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(f"{path}\n", encoding="utf-8")

    git("init", "--quiet")
    git("config", "user.name", "Fast CI")
    git("config", "user.email", "fast-ci@example.invalid")
    for path in selector["STABLE"]:
        write(f"web/{path}")
    git("add", ".")
    git("commit", "--quiet", "-m", "Materialized stable frontend fixture")
    base = git("rev-parse", "HEAD")
    for path in paths:
        write(path)
    git("add", ".")
    git("commit", "--quiet", "-m", "Materialized exact overnight changed paths")
    head = git("rev-parse", "HEAD")
    merge = git("commit-tree", "HEAD^{tree}", "-p", base, "-p", head, "-m", "Synthetic PR merge")
    git("checkout", "--detach", "--quiet", merge)

    monkeypatch.chdir(tmp_path / "web")
    pr = selector["PullRequest"](base, head, merge, str(len(paths)))
    assert selector["changed_tests"](pr) == (list(targets), full, False)


def test_complete_unclassified_overnight_scope_cannot_certify(tmp_path):
    from tests.tools.test_fast_ci_preflight_wiring import FAST_CI_IDS, attach_receipts, run_final

    flags = filters_for(*_OVERNIGHT_EVIDENCE)
    assert flags["all_paths_count"] == str(len(_OVERNIGHT_EVIDENCE))
    assert int(flags["outside_critical_count"]) + int(flags["backend_count"]) == len(_OVERNIGHT_EVIDENCE) - 1
    scope = resolve(tmp_path, flags, str(len(_OVERNIGHT_EVIDENCE)))
    assert scope["paths_complete"] == "true"
    assert scope["paths_classified"] == "false"
    assert scope["backend"] == scope["frontend"] == scope["world_package_security"] == "true"
    assert scope["docs_only"] == "false"
    # This route schedules conservative jobs, but the proven frontend
    # selection above is stable-only. Even green jobs must not certify it.
    expected = _BACKEND + _WEB + _SECURITY
    jobs = {key: {"result": "success" if key in expected else "skipped", "outputs": {}} for key in FAST_CI_IDS}
    jobs["changes"] = {"result": "success", "outputs": scope}
    proc = run_final({"jobs": JOBS}, attach_receipts(jobs))
    assert proc.returncode != 0, proc.stdout
    assert "Unclassified changed paths cannot certify Fast CI scope" in proc.stderr


def test_selector_audit_covers_its_explicit_modules_and_telemetry_inputs():
    from tools.selector_collection import CONSUMERS, OUTCOME, PROVIDER, TOURNAMENT

    source = ROOT / ".github/workflows/test-suite-selector-audit.yml"
    spec = yaml.load(source.read_text(), Loader=yaml.BaseLoader)
    paths = spec["on"]["pull_request"]["paths"]
    required = {
        str(source.relative_to(ROOT).as_posix()), *CONSUMERS, OUTCOME, PROVIDER, TOURNAMENT,
        "tools/pytest_telemetry.py", "tools/selector_collection.py", "tools/verify_critical_matrix.py",
        "tools/fast_ci_critical_witness.json", "tools/tests/**", ".github/requirements/fast-ci-linux.lock.txt",
        "tests/conftest.py", "tests/api/conftest.py", "pyproject.toml",
    }
    assert required <= set(paths)
    assert len(set(paths)) == len(paths)



@pytest.mark.parametrize("damage", ["none", "wrong-actual", "wrong-order", "wrong-event", "dirty-input",
                                    "hidden-input", "skip-worktree", "missing-artifact", "missing-digest"])
def test_owned_browser_checkout_proof_uses_real_git_and_rejects_mismatch(tmp_path, damage):
    source = ROOT / ".github/actions/verify-browser-merge/action.yml"
    spec = yaml.load(source.read_text(), Loader=yaml.BaseLoader)
    command, = spec["runs"]["steps"]

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=CI", "-c", "user.email=ci@example.invalid", *args],
            cwd=tmp_path, text=True,
        ).strip()

    git("init", "--quiet")
    input_file = tmp_path / "input.txt"
    input_file.write_text("reviewed\n")
    git("add", "input.txt")
    tree = git("write-tree")
    base = git("commit-tree", tree, "-m", "base")
    head = git("commit-tree", tree, "-m", "head")
    parents = (head, base) if damage == "wrong-order" else (base, head)
    checkout = git("commit-tree", tree, "-m", "PR", "-p", parents[0], "-p", parents[1])
    git("update-ref", "HEAD", checkout)
    if damage in ("hidden-input", "skip-worktree"):
        git("update-index", "--assume-unchanged" if damage == "hidden-input" else "--skip-worktree", "input.txt")
    if damage in ("dirty-input", "hidden-input", "skip-worktree"):
        input_file.write_text("changed\n")
    proc = subprocess.run(
        ["bash", "-eo", "pipefail", "-c", command["run"]], cwd=tmp_path, capture_output=True, check=False,
        env={
            "PATH": os.environ["PATH"], "PR_HEAD": head, "PR_BASE": base,
            "GITHUB_SHA": head if damage == "wrong-actual" else checkout,
            "GITHUB_EVENT_NAME": "workflow_dispatch" if damage == "wrong-event" else "pull_request",
            "BROWSER_ARTIFACT_ID": "" if damage == "missing-artifact" else "1234",
            "BROWSER_ARTIFACT_DIGEST": "" if damage == "missing-digest" else "d" * 64,
        },
    )
    assert (proc.returncode == 0) is (damage == "none"), proc.stderr


def test_browser_owner_mapping_matches_each_exact_scope_exception_and_workload():
    from tests.tools.test_fast_ci_preflight_wiring import BROWSER_CASES

    rules = yaml.load(step("changes", id="filter")["with"]["filters"], Loader=yaml.BaseLoader)
    owned_paths = {"scripts/" + name + ".py" for name in OWNERS}
    proof_action = ".github/actions/verify-browser-merge/action.yml"
    detected_paths = [path for flag in BROWSER_CASES for path in rules[flag] if path.startswith("scripts/")]
    assert set(detected_paths) == owned_paths and len(set(detected_paths)) == len(detected_paths)
    assert proof_action in rules["backend_core"]
    for flag, (file, job_name, command) in BROWSER_CASES.items():
        workflow_path = ".github/workflows/" + file
        scripts = [path for path in rules[flag] if path.startswith("scripts/")]
        workflow = yaml.load((ROOT / workflow_path).read_text(), Loader=yaml.BaseLoader)
        if flag == "browser_managed_viewer":
            assert not scripts
            expected = {
                "src/beta_engine/api/gen2_managed_admin.py",
                "src/beta_engine/api/gen2_managed_viewer*.py",
                "src/beta_engine/api/gen2_managed_entry_history.py",
                "src/beta_engine/api/gen2_saved_entries.py",
                "src/beta_engine/application/viewer_people_read_model.py",
                "tests/api/test_gen2_managed_viewer_entries.py",
                "tests/api/test_gen2_managed_saved_entries.py",
                "tests/support/gen2_managed.py",
                "web/src/pages/gen2/ManagedViewerEntries*",
                "web/src/pages/gen2/managedViewerRoute.ts",
                "web/scripts/gen2-managed-viewer-entries-browser.mjs",
                "web/scripts/gen2-managed-ranking-continuation-browser.mjs",
                "web/scripts/phase6-chrome.mjs",
                "web/package.json",
                "web/package-lock.json",
                ".github/requirements/fast-ci-linux.lock.txt",
                ".github/workflows/gen2-managed-viewer-browser.yml",
                ".github/actions/verify-browser-merge/action.yml",
            }
            assert set(rules[flag]) == expected == set(workflow["on"]["pull_request"]["paths"])
        else:
            assert scripts and all(file == OWNERS[Path(path).stem] + ".yml" for path in scripts)
            assert set(rules[flag]) == {proof_action, workflow_path, *scripts}
        assert proof_action in workflow["on"]["pull_request"]["paths"]
        assert workflow_path in workflow["on"]["pull_request"]["paths"]
        jobs = workflow["jobs"].values()
        owning_job, = [job for job in jobs if any(step.get("name") == command for step in job["steps"])]
        actual = owning_job["name"]
        if "${{ matrix.script }}" in actual:
            assert job_name in {
                actual.replace("${{ matrix.script }}", script)
                for script in owning_job["strategy"]["matrix"]["script"]
            }
        else:
            assert actual == job_name
        browser, = [step for step in owning_job["steps"] if step.get("name") == command]
        assert "if" not in browser and "continue-on-error" not in browser
        assert "continue-on-error" not in owning_job
        upload = owning_job["steps"][-2]
        assert upload["id"] == "preserve-browser-evidence"
        assert upload["uses"] == "actions/upload-artifact@ea165f8d65b6e75b540449e92b4886f43607fa02"
        assert upload["with"]["if-no-files-found"] == "error"
        assert upload["with"]["name"].endswith(
            "${{ github.run_attempt > 1 && format('-attempt-{0}', github.run_attempt) || '' }}"
        )
        proof = owning_job["steps"][-1]
        assert proof == {
            "name": ("Fast CI browser proof v2 ${{ github.event.pull_request.number }}:${{ github.sha }}:"
                     "${{ github.event.pull_request.base.sha }}:${{ github.run_attempt }}:"
                     "${{ steps.preserve-browser-evidence.outputs.artifact-id }}:"
                     "${{ steps.preserve-browser-evidence.outputs.artifact-digest }}"),
            "if": "github.event_name == 'pull_request'",
            "uses": "./.github/actions/verify-browser-merge",
            "with": {
                "artifact-id": "${{ steps.preserve-browser-evidence.outputs.artifact-id }}",
                "artifact-digest": "${{ steps.preserve-browser-evidence.outputs.artifact-digest }}",
            },
        }


def test_shared_proof_change_is_classified_and_requires_all_browser_owners(tmp_path):
    from tests.tools.test_fast_ci_preflight_wiring import BROWSER_CASES, FAST_CI_IDS, attach_receipts, run_final

    action = ".github/actions/verify-browser-merge/action.yml"
    scope = resolve(tmp_path, filters_for(action), "1")
    assert scope["paths_complete"] == scope["paths_classified"] == scope["backend_core"] == "true"
    assert all(scope[flag] == "true" for flag in BROWSER_CASES)
    jobs = {key: {"result": "success" if key in _BACKEND else "skipped", "outputs": {}}
            for key in FAST_CI_IDS}
    jobs["changes"] = {"result": "success", "outputs": scope}
    assert run_final({"jobs": JOBS}, attach_receipts(jobs)).returncode != 0


@pytest.mark.parametrize("file", [
    "prealpha-full-simulation-boundary-targets-browser.yml",
    "prealpha-saved-player-replay-browser.yml",
    "edition-entry-timing.yml",
    "claude-native-readers-acceptance.yml",
    "gen2-managed-viewer-browser.yml",
])
def test_changed_owner_workflow_requires_its_exact_browser_axes(tmp_path, file):
    from tests.tools.test_fast_ci_preflight_wiring import BROWSER_CASES

    scope = resolve(tmp_path, filters_for(".github/workflows/" + file), "1")
    assert scope["paths_classified"] == scope["backend_core"] == "true"
    assert {flag for flag in BROWSER_CASES if scope[flag] == "true"} == {
        flag for flag, (owner, _, _) in BROWSER_CASES.items() if owner == file
    }


_SUITE22_RECORDS = (
    "docs/diagnostics/test_suite22_overnight/frontend-proof/SHA256SUMS",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/deletion-cli.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/paths.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/frontend-fd-b4218661.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/frontend-fd-b4218661.jsonl",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/mapping.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/paths.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/replay.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/static.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/receipt/verification.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/replay.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/revision.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/static.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/verification.json",
    "docs/diagnostics/test_suite22_overnight/matrix/ambiguous-pilot.json",
    "docs/diagnostics/test_suite22_overnight/matrix/ambiguous.json",
    "docs/diagnostics/test_suite22_overnight/matrix/archive-recheck-pilot.json",
    "docs/diagnostics/test_suite22_overnight/matrix/archive-recheck.json",
    "docs/diagnostics/test_suite22_overnight/matrix/archives.json",
    "docs/diagnostics/test_suite22_overnight/matrix/collections.json",
    "docs/diagnostics/test_suite22_overnight/matrix/faults.json",
    "docs/diagnostics/test_suite22_overnight/matrix/independent-matrix-5cf56.json",
    "docs/diagnostics/test_suite22_overnight/matrix/index-cost.json",
    "docs/diagnostics/test_suite22_overnight/matrix/iter-after-pilot.json",
    "docs/diagnostics/test_suite22_overnight/matrix/iter-before-pilot.json",
    "docs/diagnostics/test_suite22_overnight/matrix/iter.json",
    "docs/diagnostics/test_suite22_overnight/matrix/local-final.json",
    "docs/diagnostics/test_suite22_overnight/matrix/local.json",
    "docs/diagnostics/test_suite22_overnight/matrix/matrix-qa-0ebd63db.json",
    "docs/diagnostics/test_suite22_overnight/matrix/matrix-scheduler-qa-0ebd63db.json",
    "docs/diagnostics/test_suite22_overnight/matrix/matrix-static-c1822271.json",
    "docs/diagnostics/test_suite22_overnight/matrix/nested.json",
    "docs/diagnostics/test_suite22_overnight/matrix/retries.json",
    "docs/diagnostics/test_suite22_overnight/matrix/schema-v2.json",
    "docs/diagnostics/test_suite22_overnight/matrix/scope.json",
    "docs/diagnostics/test_suite22_overnight/matrix/selector-paths.json",
    "docs/diagnostics/test_suite22_overnight/matrix/witness-cost.json",
)


def test_known_suite22_records_require_critical_matrix_without_docs_exemption(tmp_path):
    rules = yaml.load(step("changes", id="filter")["with"]["filters"], Loader=yaml.BaseLoader)
    prefix = "docs/diagnostics/test_suite22_overnight/"
    assert {path for path in rules["backend_core"] if path.startswith(prefix)} == set(_SUITE22_RECORDS)
    assert not any(path.startswith(prefix) for path in rules["outside_critical"])
    assert all((ROOT / path).is_file() for path in _SUITE22_RECORDS)
    scope = resolve(tmp_path, filters_for(*_SUITE22_RECORDS), str(len(_SUITE22_RECORDS)))
    assert scope["paths_complete"] == scope["paths_classified"] == scope["backend_core"] == "true"
    assert scope["docs_only"] == "false"
    from tests.tools.test_fast_ci_preflight_wiring import FAST_CI_IDS, attach_receipts, run_final

    jobs = {key: {"result": "success" if key in _BACKEND else "skipped", "outputs": {}}
            for key in FAST_CI_IDS}
    jobs["changes"] = {"result": "success", "outputs": scope}
    assert run_final({"jobs": JOBS}, attach_receipts(jobs)).returncode == 0
    jobs["backend-tests"] = {"result": "skipped", "outputs": {}}
    assert run_final({"jobs": JOBS}, attach_receipts(jobs)).returncode != 0


@pytest.mark.parametrize("unknown", [
    "docs/diagnostics/test_suite22_overnight/matrix/new-unreviewed.json",
    "docs/diagnostics/test_suite22_overnight/frontend-proof/new-script.py",
])
def test_unreviewed_suite22_record_still_fails_closed(tmp_path, unknown):
    paths = (*_SUITE22_RECORDS, unknown)
    scope = resolve(tmp_path, filters_for(*paths), str(len(paths)))
    assert scope["paths_complete"] == "true"
    assert scope["paths_classified"] == "false"
    assert scope["backend_core"] == scope["frontend"] == scope["world_package_security"] == "true"


def test_exact_phase6_fax_reference_is_backend_input_not_docs_only(tmp_path):
    path = "docs/diagnostics/gen2_phase6/reference.json"
    assert (ROOT / path).is_file()
    known = resolve(tmp_path, filters_for(path), "1")
    assert known["paths_classified"] == known["backend_core"] == "true"
    assert known["docs_only"] == "false"
    unknown = resolve(tmp_path, filters_for(path, "docs/diagnostics/gen2_phase6/unreviewed.json"), "2")
    assert unknown["paths_classified"] == "false"
    assert unknown["backend_core"] == unknown["frontend"] == unknown["world_package_security"] == "true"


@pytest.mark.parametrize("path", [
    "docs/testing/results/gen2_overnight_endurance_20261221_summary.json",
    "docs/testing/results/gen2_entry_draw_2345.json",
    "docs/testing/results/gen2_recovery_2348.json",
    "docs/testing/results/gen2_admin_2350.json",
    "docs/testing/results/gen2_windows_2352.json",
    "docs/testing/results/gen2_history_cost_20261226.json",
])
def test_exact_gen2_benchmark_results_require_backend_and_unknown_results_fail_closed(tmp_path, path):
    assert (ROOT / path).is_file()
    known = resolve(tmp_path, filters_for(path), "1")
    assert known["paths_complete"] == known["paths_classified"] == known["backend_core"] == "true"
    assert known["docs_only"] == "false"
    unknown = resolve(tmp_path, filters_for(path, "docs/testing/results/unreviewed.json"), "2")
    assert unknown["paths_complete"] == "true"
    assert unknown["paths_classified"] == "false"
    assert unknown["backend_core"] == unknown["frontend"] == unknown["world_package_security"] == "true"


@pytest.mark.parametrize("damage", ["none", "missing", "duplicate", "wrong", "skipped", "failure", "error"])
def test_managed_viewer_evidence_requires_both_exact_successful_junit_cases(tmp_path, damage):
    import sys
    import xml.etree.ElementTree as ET

    workflow = yaml.load((ROOT / ".github/workflows/gen2-managed-viewer-browser.yml").read_text(),
                         Loader=yaml.BaseLoader)
    job = workflow["jobs"]["managed-viewer"]
    command, = [s for s in job["steps"] if s.get("name", "").startswith("Saved lineage, restart")]
    validation = command["run"].split("python - <<'PY'\n", 1)[1].split("\nPY", 1)[0]
    names = [
        "test_managed_viewer_only_reads_saved_public_entries_from_its_own_lineage",
        "test_chromium_viewer_catalog_link_scope_and_historical_pages_are_read_only",
    ]
    assert all(f"tests/api/test_gen2_managed_viewer_entries.py::{name}" in command["run"] for name in names)
    root = ET.Element("testsuite")
    cases = [ET.SubElement(root, "testcase", name=name) for name in names]
    if damage == "missing":
        root.remove(cases[1])
    elif damage == "duplicate":
        cases[1].set("name", names[0])
    elif damage == "wrong":
        cases[1].set("name", "test_unrelated")
    elif damage != "none":
        ET.SubElement(cases[1], damage)
    evidence = tmp_path / "managed-viewer-evidence"
    evidence.mkdir()
    ET.ElementTree(root).write(evidence / "results.xml", encoding="utf-8")
    proc = subprocess.run([sys.executable, "-I", "-c", validation], env={**os.environ, "RUNNER_TEMP": str(tmp_path)},
                          capture_output=True, check=False)
    assert (proc.returncode == 0) is (damage == "none"), proc.stderr
