"""Exercise Fast CI's literal Ubuntu commands against real, disposable Git trees."""

import ast
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest
import yaml

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/ci.yml"
HELPER = Path("web/scripts/ci_frontend_changed.py")
JOBS = yaml.load(WORKFLOW.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)["jobs"]
JOB = JOBS["frontend-checks"]
STEPS = {step["name"]: step["run"] for step in JOB["steps"] if "run" in step}
CHANGED = "Run frontend tests changed by this PR"
LIVE = "Reject stale frontend evidence"
FULL = ["run", "test", "--", "--no-passWithNoTests"]

EXPECTED_STABLE = [
    "src/test/faxReferenceFixture.test.ts",
    "src/components/Layout.test.tsx",
    "src/pages/admin/AdminHomePage.test.tsx",
    "src/viewer/ViewerProductRunRouteContext.test.tsx",
    "src/pages/AdminRankingCandidatesPage.test.tsx",
    "src/pages/RankingPreparationPanel.test.tsx",
    "src/pages/RankingSavePanel.test.tsx",
    "src/api/rankingPreparation.test.ts",
    "src/pages/AdminRunBranchesPage.test.tsx",
    "src/admin/AdminBranchContext.test.tsx",
    "src/admin/AdminTimeContext.test.tsx",
    "src/App.runtimeSmoke.test.tsx",
    "src/pages/RunSimulationPage.historical.test.tsx",
    "src/pages/MatchTestLabPage.test.tsx",
]
STABLE = ["run", "test", "--", *EXPECTED_STABLE]


def test_selector_edits_reach_live_frontend_and_backend_contracts():
    detector = next(
        step["with"] for step in JOBS["changes"]["steps"] if step.get("id") == "filter"
    )
    filters = yaml.load(detector["filters"], Loader=yaml.BaseLoader)
    for name in ("backend", "backend_core"):
        assert HELPER.as_posix() in filters[name]
    assert "web/**" in filters["frontend"]
    assert JOB["if"] == "needs.changes.outputs.frontend == 'true'"
    assert JOB["defaults"] == {"run": {"working-directory": "web"}}
    assert "continue-on-error" not in JOB
    runs = [step for step in JOB["steps"] if "run" in step]
    assert [step.get("name") for step in runs] == [
        "Install web dependencies",
        CHANGED,
        "Run web build",
        LIVE,
        "Reject test writes to tracked files",
    ]
    assert all("if" not in step for step in runs[:-1])
    assert all("continue-on-error" not in step for step in JOB["steps"])
    assert all(step.get("shell", "bash") == "bash" for step in runs)


def test_frontend_job_keeps_baseline_build_and_freshness_receipts():
    assert STEPS["Run web build"].splitlines() == [
        "npm run build",
        r"""printf 'receipt=%s:%s\n' "$GITHUB_RUN_ID" "$GITHUB_SHA" >> "$GITHUB_OUTPUT" """.strip(),
    ]
    assert JOB["outputs"] == {
        "tests_receipt": "${{ steps.frontend-tests.outputs.receipt }}",
        "build_receipt": "${{ steps.frontend-build.outputs.receipt }}",
    }
    helper = ast.parse((ROOT / HELPER).read_text(encoding="utf-8"))
    stable = next(ast.literal_eval(node.value) for node in helper.body if isinstance(node, ast.Assign)
                  and any(isinstance(target, ast.Name) and target.id == "STABLE" for target in node.targets))
    assert list(stable) == EXPECTED_STABLE
    assert HELPER.relative_to("web").as_posix() in STEPS[CHANGED]
    assert JOB["steps"][0]["with"] == {
        "fetch-depth": "2",
        "persist-credentials": "false",
    }


def executable(path, body):
    path.write_text("#!/bin/bash\nset -eu\n" + body, encoding="utf-8")
    path.chmod(0o755)


def command_path(tmp_path):
    commands = tmp_path / "commands"
    commands.mkdir()
    (commands / "python3").symlink_to(sys.executable)
    for name in ("cmp", "mktemp"):
        (commands / name).symlink_to(shutil.which(name))
    npm = commands / "npm"
    npm.write_text(f"#!{sys.executable}\n" + r"""
import json, os, sys
from pathlib import Path
args = sys.argv[1:]
with Path(os.environ["LOG"]).open("a") as out:
    out.write("\0".join(args) + "\0\0")
if args[:6] == ["exec", "--offline", "--no", "--", "vitest", "list"]:
    file = Path(args[6].removeprefix("--json="))
    records = [{"name": "Suite > Case", "file": str(Path(path).resolve())} for path in args[7:]]
    fault = os.environ.get("TEST_PROOF_FAULT")
    if fault in ("list-missing-file", "wholly-disabled-file"):
        removed = records.pop()
        if fault == "wholly-disabled-file":
            file.with_name("disabled").write_text(removed["file"])
    elif fault == "named-project":
        records[0]["projectName"] = "optional"
    file.write_text(json.dumps(records))
    raise SystemExit(int(os.getenv("LIST_STATUS", "0")))

if args[3:4] == ["--no-passWithNoTests"]:
    success = int(os.getenv("FULL_STATUS", os.getenv("NPM_STATUS", "0")))
    if args[4:6] == ["--reporter=default", "--reporter=json"]:
        file = Path(args[6].removeprefix("--outputFile.json="))
        cases = json.loads(file.with_name("expected.json").read_text())
        results = [{"name": item["file"], "status": "passed",
                    "assertionResults": [{"ancestorTitles": ["Suite"], "title": "Case",
                                          "duration": 1.0, "status": "passed"}]} for item in cases]
        fault = os.environ.get("TEST_PROOF_FAULT")
        if fault == "result-missing-file":
            results.pop()
        elif fault == "result-duplicate-file":
            results.append(results[0])
        elif fault == "result-missing-case":
            results[0]["assertionResults"] = []
        elif fault == "result-replaced-case":
            results[0]["assertionResults"][0]["title"] = "Surrogate"
        elif fault == "result-skipped-case":
            results[0]["assertionResults"][0]["status"] = "skipped"
        elif fault == "result-pending-case":
            results[0]["assertionResults"][0]["status"] = "pending"
        elif fault == "result-unproven-execution":
            del results[0]["assertionResults"][0]["duration"]
        elif fault == "result-ambiguous-case":
            results[0]["assertionResults"][0]["title"] = "Case > Subcase"
        elif fault == "result-wrong-path":
            results[0]["name"] = "/outside/web/fixture.test.ts"
        elif fault == "result-infinite-duration":
            results[0]["assertionResults"][0]["duration"] = float("inf")
        elif fault == "result-extra-declared-skip-and-todo":
            results[0]["assertionResults"].extend([{"status": "skipped"}, {"status": "todo"}])
        elif fault == "wholly-disabled-file":
            results.append({"name": file.with_name("disabled").read_text(),
                            "status": "passed", "assertionResults": [{"status": "todo"}]})
        counts = {name: 0 for name in ("passed", "skipped", "pending", "todo")}
        for result in results:
            for assertion in result["assertionResults"]:
                counts[assertion["status"]] += 1
        report = {"success": fault != "result-not-success", "testResults": results,
                  "numTotalTests": sum(counts.values()), "numPassedTests": counts["passed"],
                  "numFailedTests": 0, "numPendingTests": counts["skipped"], "numTodoTests": counts["todo"]}
        if fault == "result-wrong-count":
            report["numTotalTests"] += 1
        if fault == "result-link":
            source = file.with_name("untrusted.json")
            source.write_text(json.dumps(report))
            file.symlink_to(source)
        elif fault != "result-not-written":
            payload = json.dumps(report)
            if fault == "result-duplicate-field":
                payload = '{"success": true, ' + payload[1:]
            file.write_text(payload)
    raise SystemExit(success)
if args[3:4] == ["src/test/faxReferenceFixture.test.ts"]:
    raise SystemExit(int(os.getenv("STABLE_STATUS", "0")))
raise SystemExit(int(os.getenv("NPM_STATUS", "0")))
""", encoding="utf-8")
    npm.chmod(0o755)
    executable(
        commands / "git",
        r"""
if [[ " $* " == *" diff "* && -n "${FAULT+x}" ]]; then
  printf '%b' "$FAULT"
  exit "${DIFF_STATUS:-0}"
fi
exec "$GIT" "$@"
""",
    )
    executable(
        commands / "gh",
        """
case "$2" in
  repos/owner/project/pulls/7) echo "$LIVE_PR" ;;
  repos/owner/project/git/ref/heads/buuk) echo "$LIVE_BASE" ;;
  *) exit 44 ;;
esac
exit "${GH_STATUS:-0}"
""",
    )
    return str(commands)


@dataclass(frozen=True)
class Project:
    repo: Path
    env: dict[str, str]

    def git(self, *args):
        return subprocess.check_output(
            [
                self.env["GIT"],
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                *args,
            ],
            cwd=self.repo,
            env=self.env,
            text=True,
        ).strip()

    def commit(self, name, *parents):
        self.git("add", "-A")
        return self.git("commit-tree", self.git("write-tree"), "-m", name, *parents)

    def prepare(self, files, count, *, other_paths=None):
        base = self.commit("base")
        changed = {f"web/src/{name}": text for name, text in files.items()}
        changed.update(other_paths or {})
        for name, text in changed.items():
            target = self.repo / name
            if text is None:
                target.unlink()
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(text)
        head = self.commit("head", "-p", base)
        checkout = self.commit("checkout", "-p", base, "-p", head)
        self.git("update-ref", "HEAD", checkout)
        self.env.update(
            BASE_SHA=base,
            HEAD_SHA=head,
            GITHUB_SHA=checkout,
            CHANGED_FILES=str(count),
            LIVE_PR=f"open\tbuuk\t{base}\t{head}",
            LIVE_BASE=base,
        )

    def run(self, step=CHANGED, *, ok=True, **overrides):
        log = Path(self.env["LOG"])
        log.write_bytes(b"")
        receipt = Path(self.env["GITHUB_OUTPUT"])
        receipt.write_bytes(b"")
        result = subprocess.run(
            [
                "/bin/bash",
                "--noprofile",
                "--norc",
                "-eo",
                "pipefail",
                "-c",
                STEPS[step],
            ],
            cwd=self.repo / "web",
            env={**self.env, **overrides},
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert (result.returncode == 0) == ok, (result.stdout, result.stderr)
        expected = ""
        if ok and step in (CHANGED, "Run web build"):
            expected = f"receipt={self.env['GITHUB_RUN_ID']}:{self.env['GITHUB_SHA']}\n"
        assert receipt.read_text() == expected
        return [
            [key.split("=", 1)[0] + "=<tmp>" if key.startswith(("--json=", "--outputFile.json=")) else key
             for key in row.split("\0")]
            for row in log.read_text().split("\0\0") if row
        ]


@pytest.fixture
def project(tmp_path):
    if sys.platform == "win32":
        pytest.skip("The frontend job runs its Bash step on ubuntu-latest")
    repo = tmp_path / "project"
    src = repo / "web/src"
    src.mkdir(parents=True)
    (repo / HELPER).parent.mkdir()
    shutil.copyfile(ROOT / HELPER, repo / HELPER)
    env = {
        "PATH": command_path(tmp_path),
        "GIT": shutil.which("git"),
        "LOG": str(tmp_path / "argv"),
        "RUNNER_TEMP": str(tmp_path),
        "GITHUB_OUTPUT": str(tmp_path / "workflow-output"),
        "GITHUB_RUN_ID": "927",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GITHUB_REPOSITORY": "owner/project",
        "GITHUB_BASE_REF": "buuk",
        "PR_NUMBER": "7",
    }
    project = Project(repo, env)
    project.git("init", "-q")
    for name in [
        "Card.tsx",
        "Card.test.tsx",
        "NoPair.ts",
        "NoPair.test.tsx",
        "plain.css",
    ]:
        (src / name).write_text(name)
    for item in EXPECTED_STABLE:
        test = repo / "web" / item
        test.parent.mkdir(parents=True, exist_ok=True)
        test.write_text(item)
    return project


def test_direct_and_colocated_tests_keep_stable_overlap_and_literal_paths(project):
    fixed = "components/Layout.test.tsx"
    project.prepare(
        {
            "Card.tsx": "change",
            "Card.test.tsx": "test",
            fixed: "also stable",
            "a b.test.ts": "new",
        },
        4,
    )
    calls = project.run()
    assert f"src/{fixed}" in calls[0]
    assert calls == [
        STABLE,
        ["run", "test", "--", "src/Card.test.tsx", "src/a b.test.ts", f"src/{fixed}"],
        FULL,
    ]


def test_direct_test_can_be_an_input_to_another_test(project):
    direct = "pages/viewer/ViewerReadModelRouteIntegration.test.tsx"
    project.prepare({direct: "changed"}, 1)
    # ViewerPhase1FinalReleaseGuard reads this test's source. A successful
    # run of just the edited file cannot prove that the guard still passes.
    assert project.run() == [STABLE, ["run", "test", "--", f"src/{direct}"], FULL]


@pytest.mark.parametrize(
    "path",
    [
        "web/src/NoPair.ts",
        "web/src/plain.css",
        "web/src/test/setup.ts",
        "web/vite.config.ts",
        "web/package-lock.json",
        "config/world_packages/fax/profile.json",
        ".github/workflows/ci.yml",
        "docs/viewer_phase_1_manual_qa.md",
    ],
)
def test_shared_or_unpaired_inputs_require_full_vitest(project, path):
    project.prepare({}, 1, other_paths={path: "changed"})
    assert project.run() == [STABLE, FULL]


def test_mixed_unpaired_typescript_and_css_keep_stable_and_full_suite(project):
    # #2257 checked that NoPair.test.tsx was not fabricated as a colocated
    # pair for NoPair.ts. Keep that contract without restoring the narrower
    # baseline-only rule: both changed inputs independently need full scope.
    project.prepare({"NoPair.ts": "new", "plain.css": "css"}, 2)
    assert project.run() == [STABLE, FULL]
    assert project.run(ok=False, FULL_STATUS="1") == [STABLE, FULL]


def test_a_successful_colocated_run_does_not_mask_full_suite_failure(project):
    project.prepare({"Card.tsx": "changed"}, 1)
    assert project.run(ok=False, FULL_STATUS="1") == [
        STABLE,
        ["run", "test", "--", "src/Card.test.tsx"],
        FULL,
    ]


def test_backend_only_diff_does_not_invent_new_frontend_scope(project):
    project.prepare({}, 1, other_paths={"src/beta_engine/example.py": "changed"})
    assert project.run() == [STABLE]


@pytest.mark.parametrize("kind", ["absent-from-index", "clean-tracked-symlink"])
def test_missing_stable_file_cannot_use_compatibility_path_to_earn_receipt(project, kind):
    missing = project.repo / "web" / EXPECTED_STABLE[0]
    missing.unlink()
    if kind == "clean-tracked-symlink":
        missing.symlink_to(project.repo / "web" / EXPECTED_STABLE[1])
    project.prepare({}, 1, other_paths={"src/beta_engine/example.py": "changed"})
    assert project.run(ok=False) == [FULL]


def test_removed_source_adds_full_scope_without_losing_materialized_targets(project):
    project.prepare({"Card.tsx": None, "new.test.ts": "new"}, 2)
    expected = [STABLE, ["run", "test", "--", "src/Card.test.tsx", "src/new.test.ts"], FULL]
    assert project.run() == expected
    assert project.run(ok=False, NPM_STATUS="1") == expected


def test_rename_preserves_the_old_path_as_evidence(project):
    project.prepare({"NoPair.ts": None, "Move.ts": "NoPair.ts"}, 1)
    assert project.run() == [STABLE, FULL]


def test_removed_direct_test_cannot_be_satisfied_by_the_rest_of_the_suite(project):
    project.prepare({"Card.test.tsx": None}, 1)
    assert project.run(ok=False) == [STABLE, FULL]


def test_direct_test_renaming_still_requires_the_new_target(project):
    project.prepare({"Card.test.tsx": None, "Move.test.tsx": "Card.test.tsx"}, 1)
    assert project.run() == [STABLE, ["run", "test", "--", "src/Move.test.tsx"], FULL]


def test_direct_test_renamed_as_a_source_is_still_lost(project):
    project.prepare({"Card.test.tsx": None, "Move.tsx": "Card.test.tsx"}, 1)
    assert project.run(ok=False) == [STABLE, FULL]


def test_diff_failures_never_earn_a_pass_from_full_tests(project):
    project.prepare({"Card.tsx": "prod"}, 1)
    for fault in [
        {"FAULT": "", "DIFF_STATUS": "92"},
        {"FAULT": r"M\0web/src/Card.tsx\0", "DIFF_STATUS": "91"},
        {"FAULT": r"M\0web/src/Card.tsx"},
        {"FAULT": r"M\0web/src/NoPair.ts\0"},
        {"FAULT": r"U\0web/src/Card.tsx\0"},
        {"CHANGED_FILES": "2"},
        {"BASE_SHA": ""},
        {"HEAD_SHA": project.env["BASE_SHA"]},
        {"GITHUB_SHA": project.env["HEAD_SHA"]},
    ]:
        assert project.run(ok=False, **fault) == [FULL]


def test_hidden_or_missing_files_cannot_become_no_candidates(project):
    project.prepare({"Card.tsx": "prod"}, 1)
    project.git("update-index", "--skip-worktree", "web/src/Card.test.tsx")
    assert project.run(ok=False) == [FULL]


def test_test_failure_and_stale_live_pair_block_success(project):
    project.prepare({"Card.tsx": "prod"}, 1)
    assert project.run(ok=False, NPM_STATUS="1") == [
        STABLE,
        ["run", "test", "--", "src/Card.test.tsx"],
        FULL,
    ]
    assert not project.run(LIVE)
    for wrong in [
        {"LIVE_BASE": project.env["HEAD_SHA"]},
        {"LIVE_PR": "closed"},
        {"GH_STATUS": "9"},
    ]:
        assert not project.run(LIVE, ok=False, **wrong)


def test_changed_selector_bytes_force_full_and_failure_even_when_hidden(project):
    project.prepare({"Card.tsx": "changed"}, 1)
    project.git("update-index", "--assume-unchanged", str(HELPER))
    (project.repo / HELPER).write_text("raise SystemExit(0)")
    assert project.run(ok=False) == [FULL]


def test_committed_noop_selector_still_requires_completion(project):
    (project.repo / HELPER).write_text("raise SystemExit(0)")
    project.prepare({"Card.tsx": "change"}, 1)
    assert project.run(ok=False) == [FULL]


@pytest.mark.parametrize("name", ["selector.py", "expected", "completed"])
@pytest.mark.parametrize("kind", ["file", "link", "dangling"])
def test_receipts_never_overwrite_an_occupied_path(project, tmp_path, name, kind):
    project.prepare({"Card.tsx": "prod"}, 1)
    directory = tmp_path / "reserved"
    directory.mkdir()
    target = directory / name
    origin = tmp_path / "origin"
    if kind == "file":
        target.write_bytes(b"keep")
    else:
        if kind == "link":
            origin.write_bytes(b"keep")
        target.symlink_to(origin)
    tools = tmp_path / "override"
    tools.mkdir()
    executable(tools / "mktemp", 'echo "$RUNNER_TEMP/reserved"')
    path = str(tools) + os.pathsep + project.env["PATH"]
    assert project.run(ok=False, PATH=path) == [FULL]
    assert list(directory.iterdir()) == [target]
    if kind == "dangling":
        assert target.is_symlink() and not origin.exists()
    else:
        assert target.read_bytes() == b"keep"


@pytest.mark.parametrize(
    "receipt",
    ["b'wrong'", "sha[:-1]", "sha + b'\\n'", "sha + bytes([0])"],
    ids=["wrong", "truncated", "appended-lf", "appended-nul"],
)
def test_completion_requires_exact_checkout_bytes(project, receipt):
    (project.repo / HELPER).write_text(
        "import os\n"
        "sha = os.environ['GITHUB_SHA'].encode('ascii')\n"
        f"os.write(3, {receipt})\n"
    )
    project.prepare({"Card.tsx": "change"}, 1)
    assert project.run(ok=False) == [FULL]


def test_selector_refuses_a_receipt_path_argument(project, tmp_path):
    project.prepare({"Card.tsx": "change"}, 1)
    target = tmp_path / "unauthorized"
    result = subprocess.run(
        [sys.executable, "-I", str(project.repo / HELPER), str(target)],
        cwd=project.repo / "web",
        env=project.env,
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert result.returncode != 0 and b"takes no path arguments" in result.stderr
    assert not target.exists()


def test_missing_direct_test_falls_back_and_fails(project):
    project.prepare({"Card.test.tsx": "changed"}, 1)
    (project.repo / "web/src/Card.test.tsx").unlink()
    assert project.run(ok=False) == [FULL]



def test_failed_build_produces_no_evidence_receipt(project):
    project.prepare({"Card.tsx": "prod"}, 1)
    assert project.run("Run web build") == [["run", "build"]]
    assert project.run("Run web build", ok=False, NPM_STATUS="1") == [["run", "build"]]


@pytest.fixture
def pinned_vitest_project(project):
    web = project.repo / "web"
    (web / "package.json").write_text(json.dumps({"scripts": {"test": "vitest run"}}))
    (web / "package-lock.json").write_text(json.dumps({"packages": {"node_modules/vitest": {"version": "4.1.12"}}}))
    node = web / "node_modules/vitest"
    node.mkdir(parents=True)
    (node / "package.json").write_text(json.dumps({"version": "4.1.12"}))
    (project.repo / ".gitignore").write_text("node_modules/\n")
    return project


def combined_calls(extra=()):
    targets = list(dict.fromkeys([*EXPECTED_STABLE, *extra]))
    return [
        ["exec", "--offline", "--no", "--", "vitest", "list", "--json=<tmp>", *targets],
        [*FULL, "--reporter=default", "--reporter=json", "--outputFile.json=<tmp>"],
    ]


def test_supported_full_run_executes_stable_and_changed_cases_once(pinned_vitest_project):
    case = pinned_vitest_project
    fixed = "components/Layout.test.tsx"
    case.prepare({"Card.tsx": "prod", fixed: "overlap", "a b.test.ts": "new"}, 3)
    assert case.run() == combined_calls(["src/Card.test.tsx", "src/a b.test.ts", f"src/{fixed}"])


@pytest.mark.parametrize("fault", [
    "list-missing-file",
    "result-missing-file",
    "result-duplicate-file",
    "result-missing-case",
    "result-replaced-case",
    "result-skipped-case",
    "result-pending-case",
    "result-unproven-execution",
    "result-ambiguous-case",
    "result-wrong-path",
    "result-link",
    "result-not-written",
    "result-not-success",
    "result-wrong-count",
    "result-infinite-duration",
    "result-duplicate-field",
])
def test_bad_combined_result_never_emits_frontend_receipt(pinned_vitest_project, fault):
    case = pinned_vitest_project
    case.prepare({"Card.tsx": "prod"}, 1)
    assert case.run(ok=False, TEST_PROOF_FAULT=fault) == combined_calls(["src/Card.test.tsx"])


def test_combined_path_requires_successful_collection_and_execution(pinned_vitest_project):
    case = pinned_vitest_project
    case.prepare({"Card.tsx": "prod"}, 1)
    expected = combined_calls(["src/Card.test.tsx"])
    assert case.run(ok=False, LIST_STATUS="1") == expected[:1]
    assert case.run(ok=False, FULL_STATUS="1") == expected


def test_unsupported_npm_hook_retains_original_coverage(pinned_vitest_project):
    case = pinned_vitest_project
    (case.repo / "web/package.json").write_text(json.dumps({"scripts": {
        "test": "vitest run", "pretest": "node script.mjs",
    }}))
    case.prepare({"Card.tsx": "prod"}, 1)
    assert case.run() == [STABLE, ["run", "test", "--", "src/Card.test.tsx"], FULL]


def test_narrow_scope_runs_only_the_original_stable_tests(pinned_vitest_project):
    case = pinned_vitest_project
    case.prepare({}, 1, other_paths={"src/beta_engine/example.py": "changed"})
    assert case.run() == [STABLE]


def test_declared_skip_and_todo_do_not_replace_required_cases(pinned_vitest_project):
    case = pinned_vitest_project
    case.prepare({"Card.tsx": "prod"}, 1)
    assert case.run(TEST_PROOF_FAULT="result-extra-declared-skip-and-todo") == combined_calls(["src/Card.test.tsx"])


@pytest.mark.parametrize("reason, proof_attempts", [("named-project", 1), ("wholly-disabled-file", 2)])
def test_unsupported_combined_scope_keeps_original_vitest_executions(pinned_vitest_project, reason, proof_attempts):
    case = pinned_vitest_project
    case.prepare({"Card.tsx": "prod"}, 1)
    assert case.run(TEST_PROOF_FAULT=reason) == [
        *combined_calls(["src/Card.test.tsx"])[:proof_attempts],
        STABLE, ["run", "test", "--", "src/Card.test.tsx"], FULL,
    ]
