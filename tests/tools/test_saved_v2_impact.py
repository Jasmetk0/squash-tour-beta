"""PR scope evidence from real, disposable Git objects. Never change the working repo."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml

from tools import saved_v2_impact as impact

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ".github/workflows/saved-v2-acceptance.yml"
FIXTURE = '''import pytest
pytestmark = pytest.mark.pr_critical

@pytest.fixture(scope="module")
def digest_seed(tmp_path_factory):
    root = tmp_path_factory.mktemp("v2-digest")
    live, seed = root / "live.db", root / "seed.db"
    yield seed
    assert intact(seed)

def _private_copy(source, target):
    copyfileobj(source, target)
    assert identical(source, target)

def test_read(digest_seed):
    assert verified(digest_seed)
'''


def git(*args):
    return subprocess.check_output(["git", *args], text=True, stderr=subprocess.PIPE).strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    # Avoid inheriting a surrounding checkout's staging area or object paths.
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(name, raising=False)
    root = tmp_path / "source"
    root.mkdir()
    monkeypatch.chdir(root)
    git("init", "--quiet")
    git("config", "user.name", "Selection test")
    git("config", "user.email", "selection@example.invalid")
    git("config", "commit.gpgsign", "false")
    git("config", "core.autocrlf", "false")
    leaf = Path(impact.LEAF)
    leaf.parent.mkdir(parents=True)
    leaf.write_bytes(FIXTURE.encode())
    Path("src").mkdir()
    Path("src/runtime.py").write_text("generation = 1\n")
    git("add", ".")
    git("commit", "-qm", "base")
    monkeypatch.setattr(impact, "REVIEWED", impact.inputs(impact.tree("HEAD")))
    monkeypatch.setattr(impact, "REVIEWED_CONTRACT", impact.contract(FIXTURE.encode()))
    return leaf


def pair():
    base = git("rev-parse", "HEAD")
    git("add", "--all")
    git("commit", "--allow-empty", "-qm", "candidate")
    head = git("rev-parse", "HEAD")
    # Model the two-parent checkout supplied by pull_request.
    tested = git("commit-tree", "HEAD^{tree}", "-p", base, "-p", head, "-m", "test merge")
    git("checkout", "--detach", "-q", tested)
    return {"event": "pull_request", "base": base, "head": head, "tested": tested,
            "current": f"{base} {head} 1"}


@pytest.mark.parametrize("edit", [
    FIXTURE + "\n# Documentation\n",
    FIXTURE.replace("seed.db", "reference-52.db"),
    FIXTURE.replace("copyfileobj(source, target)", "copyfileobj(source, target, length=65536)"),
])
def test_isolated_digest_preparation_is_narrow_and_auditable(repo, edit):
    repo.write_bytes(edit.encode())
    decision = impact.select(**pair())
    assert decision.isolated, decision
    assert decision.inputs == impact.REVIEWED
    assert decision.before != decision.after and len(decision.after) == 40


@pytest.mark.parametrize(("old", "new"), [
    ("seed.db", "../shared.db"), ("seed.db", "live.db"),
    ("pr_critical", "smoke"), ("yield seed", "yield live"),
    ("yield seed", "pytest.importorskip('elsewhere')\n    yield seed"),
    ("yield seed", "yield seed\n    return"),
    ("yield seed", "yield __import__('new')"),
    ("yield seed", "from importlib import import_module\n    yield import_module(name)"),
    ("assert intact(seed)", "if False: assert intact(seed)"),
    ("def test_read", "def removed"), ("def test_read", "@pytest.mark.skip\ndef test_read"),
    ("copyfileobj(source, target)", "copyfileobj(source, target, length=0)"),
    ("verified(digest_seed)", "True"), ("def test_read", "def ???"),
])
def test_unreviewed_body_dynamic_import_or_lost_contract_cannot_match(old, new):
    assert old in FIXTURE
    changed = FIXTURE.replace(old, new).encode()
    if new == "def ???":
        with pytest.raises(SyntaxError):
            impact.contract(changed)
    else:
        assert impact.contract(changed) != impact.contract(FIXTURE.encode())


@pytest.mark.parametrize("path", [
    "src/runtime.py", "tests/conftest.py", "tests/api/conftest.py",
    "tests/api/test_calendar_tour_flow.py", "tests/api/test_saved_v2_long_seasons.py",
    "tests/api/test_saved_v2_http.py", "tools/saved_v2_impact.py", WORKFLOW,
    ".github/requirements/fast-ci-linux.lock.txt", "pyproject.toml", "pytest.toml",
    "config/unknown", "tests/support/sqlite_seed.py", "tools/dynamic.py",
])
def test_any_extra_change_runs_every_clock_even_with_wrong_file_count(repo, path):
    repo.write_bytes((FIXTURE + "# isolated?\n").encode())
    other = Path(path)
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_bytes(b"# changed\n")
    assert not impact.select(**pair()).isolated


@pytest.mark.parametrize("action", ["production", "delete", "rename", "empty", "dirty", "sparse"])
def test_other_diffs_cannot_qualify(repo, action):
    if action == "production":
        Path("src/runtime.py").write_text("changed = 1\n")
    if action == "delete":
        repo.unlink()
    if action == "rename":
        repo.rename(repo.with_name("test_moved.py"))
    if action in ("dirty", "sparse"):
        repo.write_bytes((FIXTURE + "# leaf\n").encode())
    pins = pair()
    if action == "dirty":
        Path("src/runtime.py").write_text("different = 1\n")
    if action == "sparse":
        git("update-index", "--skip-worktree", "src/runtime.py")
    assert not impact.select(**pins).isolated


def test_manual_stale_missing_or_mismatched_event_evidence_cannot_skip(repo):
    repo.write_bytes((FIXTURE + "# leaf").encode())
    pins = pair()
    assert impact.select(**pins).isolated
    for changes in (
        {"event": "workflow_dispatch"}, {"event": "push"}, {"current": ""},
        {"current": f"{'f' * 40} {pins['head']} 1"}, {"current": f"{pins['base']} {pins['head']} 2"},
        {"tested": pins["head"]}, {"tested": ""}, {"base": "--help"},
        {"base": "e" * 40, "current": f"{'e' * 40} {pins['head']} 1"},
    ):
        assert not impact.select(**(pins | changes)).isolated


@pytest.mark.parametrize("bad", [b"", b"M", b"M\0extra", b"D\0x\0", b"M\0unknown\tname\0", b"M\0a\ntests/api/renamed.py\0", None])
def test_missing_or_invalid_git_diff(repo, bad, monkeypatch):
    repo.write_bytes((FIXTURE + "# note").encode())
    pins = pair()
    original = impact.git

    def broken(*args):
        if args[0] == "diff":
            if bad is None:
                raise subprocess.CalledProcessError(1, ["git"])
            return bad
        return original(*args)

    monkeypatch.setattr(impact, "git", broken)
    assert not impact.select(**pins).isolated


@pytest.mark.parametrize("dependency", ["src/runtime.py", "pytest.toml", "unknown.py", "conftest.py", impact.LEAF])
def test_previous_base_drift_requires_a_new_review(repo, dependency):
    path = Path(dependency)
    path.write_text(FIXTURE.replace("pr_critical", "smoke") if path == repo else "drift = 1")
    git("add", "--all")
    git("commit", "-qm", "intervening change")
    repo.write_bytes(repo.read_bytes() + b"\n# leaf")
    assert not impact.select(**pair()).isolated


def test_plausible_but_truncated_mixed_diff_cannot_override_tree_evidence(repo, monkeypatch):
    repo.write_bytes((FIXTURE + "# isolated?\n").encode())
    Path("src/runtime.py").write_text("generation = 2\n")
    pins = pair()
    original = impact.git

    def incomplete(*args):
        if args[0] == "diff":
            return b"M\0" + impact.LEAF.encode() + b"\0"
        return original(*args)

    monkeypatch.setattr(impact, "git", incomplete)
    decision = impact.select(**pins)
    assert not decision.isolated and decision.reason == "tree, mode or diff mismatch"


@pytest.mark.parametrize("damage", ["dirty_ignored", "hidden_index", "missing", "mode", "reversed"])
def test_hidden_checkout_or_wrong_tree_never_qualifies(repo, damage):
    repo.write_bytes((FIXTURE + "# isolated?\n").encode())
    pins = pair()
    assert impact.select(**pins).isolated
    if damage == "dirty_ignored":
        git("config", "status.showUntrackedFiles", "no")
        Path("newfile.py").write_text("extra = True")
    if damage == "hidden_index":
        git("update-index", "--assume-unchanged", "src/runtime.py")
        Path("src/runtime.py").write_text("dirty = True")
    if damage == "missing":
        Path("src/runtime.py").unlink()
    if damage == "mode":
        git("update-index", "--chmod=+x", impact.LEAF)
        head = git("commit-tree", git("write-tree"), "-p", pins["base"], "-m", "executable change")
        pins["head"] = head
        pins["current"] = f"{pins['base']} {head} 1"
    if damage in ("mode", "reversed"):
        parents = [pins["base"], pins["head"]]
        if damage == "reversed":
            parents.reverse()
        tested = git("commit-tree", pins["head"] + "^{tree}", "-p", parents[0], "-p", parents[1], "-m", "probe")
        git("checkout", "--detach", "-q", tested)
        pins["tested"] = tested
    assert not impact.select(**pins).isolated


def test_cli_manual_evidence(tmp_path, monkeypatch, capsys):
    for name in ("GITHUB_STEP_SUMMARY", "GITHUB_OUTPUT"):
        monkeypatch.setenv(name, str(tmp_path / name))
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("BASE_SHA", "untrusted\nvalue")
    impact.main()
    assert (tmp_path / "GITHUB_OUTPUT").read_text() == "isolated=false\n"
    report = (tmp_path / "GITHUB_STEP_SUMMARY").read_text()
    assert "Run all three clocks" in report and "untrusted" not in report
    assert json.loads(report.split("```json\n")[1].split("```")[0])["isolated"] is False
    assert report in capsys.readouterr().out


def test_saved_seasons_keep_manual_ready_and_exact_legacy_evidence():
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    assert "workflow_dispatch" in workflow["on"]
    event = workflow["on"]["pull_request"]
    assert set(event["types"]) == {"opened", "synchronize", "reopened", "ready_for_review"}
    assert {
        WORKFLOW, "tools/saved_v2_impact.py", "tests/tools/test_saved_v2_impact.py",
        "tests/api/test_saved_v2_*.py", "tests/api/test_native_season_archive_wide.py",
        "tests/infrastructure/test_saved_v2_*.py", "tests/api/test_calendar_tour_flow.py",
        "tests/conftest.py", "tests/api/conftest.py", "pyproject.toml",
        "tests/support/sqlite_seed.py",
        "src/beta_engine/infrastructure/db/saved_v2_*.py",
        "src/beta_engine/infrastructure/db/native_fork_source_projection.py",
        "src/beta_engine/infrastructure/db/repositories.py",
        ".github/requirements/fast-ci-linux.lock.txt",
    } <= set(event["paths"])
    jobs = workflow["jobs"]
    scope = jobs["scope"]
    assert "continue-on-error" not in scope
    assert "github.event.pull_request.changed_files == 1" in scope["if"]
    compare = next(step for step in scope["steps"] if step.get("id") == "impact")
    assert "git diff --quiet" in compare["run"] and "isolated=false" in compare["run"]
    assert "GH_TOKEN" not in compare["env"]
    assert scope["outputs"]["isolated"] == "${{ steps.impact.outputs.isolated }}"
    run = jobs["saved-v2-seasons"]
    assert run["needs"] == "scope"
    assert "github.event.pull_request.draft == false" in run["if"]
    assert "always() && !cancelled()" in run["if"]
    assert ("github.event_name != 'pull_request' || needs.scope.result != 'success' || "
            "needs.scope.outputs.isolated != 'true'") in run["if"]
    assert run["strategy"] == {"fail-fast": "false", "matrix": {"clock": ["w52", "w61", "w80"]}}
    assert run["timeout-minutes"] == "300"
    install, execute, upload, guard = run["steps"][-4:]
    assert "--require-hashes" in install["run"]
    assert "unset GITHUB_EVENT_NAME" in execute["run"]
    assert 'tests/api/test_saved_v2_long_seasons.py::test_saved_v2_two_closed_seasons_save_restart_restore[${CLOCK}]' in execute["run"]
    assert execute["env"]["CLOCK"] == "${{ matrix.clock }}"
    assert upload["if"] == "failure()" and "before-restore" in upload["with"]["name"]
    assert guard["if"] == "always()" and "git diff --exit-code HEAD -- ." in guard["run"]
