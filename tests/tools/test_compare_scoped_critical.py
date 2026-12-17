"""Fail-closed local collection comparison, not production CI evidence."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools import compare_scoped_critical as probe

pytestmark = pytest.mark.smoke
IDENTITY = {"checkout": "fixed for the local unit test"}
ONE = ["tests/test_one.py::test_case[1]", ["value"], ["pr_critical", "parametrize"]]
TWO = ["tests/test_one.py::test_case[2]", ["value"], ["pr_critical", "parametrize"]]
OTHER = ["tests/test_other.py::test_case", [], ["pr_critical"]]


def make_plan(shards, *, identity=IDENTITY):
    body = {"schema": 1, "identity": identity, "shards": shards}
    return {**body, "plan_sha256": probe.digest(body)}


def test_local_plan_requires_intact_identity_and_disjoint_real_module_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    files = {probe.module(ONE[0]), probe.module(OTHER[0])}
    for name in sorted(files):
        path = Path(name)
        path.parent.mkdir(exist_ok=True)
        path.touch()
    seen = []
    monkeypatch.setattr(probe, "check_collection", seen.append)
    plan = make_plan([[ONE, TWO], [OTHER]])
    probe.validate_plan(plan, IDENTITY, files)
    assert seen == [{ONE[0], TWO[0], OTHER[0]}]
    with pytest.raises(ValueError, match="current checkout or settings"):
        probe.validate_plan(plan, {"checkout": "moved"}, files)
    with pytest.raises(ValueError, match="Unsupported or damaged"):
        probe.validate_plan({**plan, "shards": [[ONE]]}, IDENTITY, files)
    with pytest.raises(ValueError, match="Duplicate"):
        probe.validate_plan(make_plan([[ONE, ONE], [OTHER]]), IDENTITY, files)
    with pytest.raises(ValueError, match="split between"):
        probe.validate_plan(make_plan([[ONE], [TWO, OTHER]]), IDENTITY, files)
    with pytest.raises(ValueError, match="Untracked or noncanonical"):
        probe.validate_plan(plan, IDENTITY, {probe.module(ONE[0])})
    with pytest.raises(ValueError, match="Invalid local case"):
        probe.validate_plan(make_plan([[[ONE[0], [1], ["pr_critical"]]]]), IDENTITY, files)
    assert probe.choose_probe(plan, ["tests/test_one.py"]) == [ONE, TWO]
    with pytest.raises(ValueError, match="contained in exactly one"):
        probe.choose_probe(plan, sorted(files))


@pytest.mark.parametrize("drift", ["order", "fixture", "marker", "missing", "none"])
def test_execution_hook_refuses_changed_rosters_before_fixture_setup(tmp_path, drift):
    root = Path(__file__).resolve().parents[2]
    source = tmp_path / "test_cases.py"
    source.write_text(
        "from pathlib import Path\nimport pytest\n"
        "pytestmark = pytest.mark.pr_critical\n"
        "@pytest.fixture(autouse=True)\n"
        'def mark_started(): Path("started").touch()\n'
        '@pytest.mark.parametrize("value", [1, 2])\n'
        "def test_case(value): assert value in [1, 2]\n",
        encoding="utf-8",
    )
    rows = [
        [
            f"test_cases.py::test_case[{n}]",
            ["mark_started", "value"],
            ["parametrize", "pr_critical"],
        ]
        for n in (1, 2)
    ]
    if drift == "order":
        rows.reverse()
    elif drift == "fixture":
        rows[0][1].pop(0)
    elif drift == "marker":
        rows[0][2].pop(0)
    elif drift == "missing":
        rows.pop()
    command = """
import json
import sys
import pytest
from tools.compare_scoped_critical import Observe
raise SystemExit(pytest.main(['-o','addopts=','-p','no:cacheprovider','-qq','-m','pr_critical','test_cases.py'],
    plugins=[Observe(expected=json.loads(sys.argv[1]))]))
"""
    result = subprocess.run(
        [sys.executable, "-c", command, json.dumps(rows)],
        cwd=tmp_path,
        check=False,
        env={
            **os.environ,
            "PYTHONPATH": str(root),
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTEST_ADDOPTS": "",
        },
        capture_output=True,
        text=True,
        timeout=30,
    )
    if drift == "none":
        assert result.returncode == 0, (result.stdout, result.stderr)
        assert (tmp_path / "started").exists()
    else:
        assert result.returncode != 0 and "Ordered local cases" in result.stdout + result.stderr
        assert not (tmp_path / "started").exists()


@pytest.mark.parametrize(
    ("drift", "error"),
    [
        ("early_exit", "did not enter the execution loop"),
        ("repeat_case", "non-passing ordered pytest execution phases"),
        ("skip", "non-passing ordered pytest execution phases"),
        ("xfail", "non-passing ordered pytest execution phases"),
        ("no_teardown", "non-passing ordered pytest execution phases"),
        ("complete", None),
    ],
)
def test_complete_execution_requires_exact_passed_phases(drift, error):
    expected = [ONE, TWO]
    observation = probe.Observe(expected=expected)
    observation.cases = expected.copy()
    observation.phases = [
        [row[0], phase, "passed", False, None]
        for row in expected
        for phase in ("setup", "call", "teardown")
    ]
    if drift == "early_exit":
        observation.cases = []
    elif drift == "repeat_case":
        observation.phases[3:] = observation.phases[:3]
    elif drift == "skip":
        observation.phases[1][2:] = ["skipped", False, "unplanned"]
    elif drift == "xfail":
        observation.phases[1][3] = True
    elif drift == "no_teardown":
        observation.phases.pop()
    if error is None:
        probe.require_complete_execution(expected, observation)
    else:
        with pytest.raises(ValueError, match=error):
            probe.require_complete_execution(expected, observation)


def test_fixture_trace_distinguishes_same_filename_and_line_without_runner_paths(tmp_path):
    from types import SimpleNamespace

    def indirection():
        return object()

    def origin(checkout, relative):
        code = indirection.__code__.replace(
            co_filename=str(checkout / relative), co_firstlineno=1,
        )
        fixture = SimpleNamespace(func=SimpleNamespace(__code__=code))
        return probe.fixture_origin(fixture, checkout)

    a = origin(tmp_path / "left", "tests/suba/conftest.py")
    b = origin(tmp_path / "left", "tests/subb/conftest.py")
    assert a != b
    assert a == origin(tmp_path / "right", "tests/suba/conftest.py")
    assert a == ["checkout", "tests/suba/conftest.py", 1]
