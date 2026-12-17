"""Actual pytest A/B drift controls plus loss-of-evidence unit checks."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import prove_fast_ci_scoped_semantics as proof
from tools.fast_ci_scoped_plan import collection_digest


@pytest.mark.parametrize(("a", "b"), [
    (True, 1), (-0.0, 0.0), ([1], (1,)), (b"1", "1"),
    ({"a": 1, "b": 2}, {"b": 2, "a": 1}),
])
def test_semantic_values_do_not_erase_type_float_bits_or_iteration_order(a, b):
    assert json.dumps(proof.semantic_value(a)) != json.dumps(proof.semantic_value(b))


def test_opaque_python_objects_never_get_an_optimistic_digest():
    class CannotRepresent:
        def __repr__(self):
            raise AssertionError("This must not call application repr")

    with pytest.raises(ValueError, match="Unsupported scoped semantic value type"):
        proof.semantic_value(CannotRepresent())


def test_fixture_dependency_and_callspec_scope_are_independent_semantics():
    def seed():
        return 17

    owner = SimpleNamespace(baseid="tests", scope="module", func=seed,
                            argnames=("dependency",), params=(17,))
    item = SimpleNamespace(
        nodeid="tests/test_selected.py::test_case[stable]", fixturenames=["dependency", "seed"],
        _fixtureinfo=SimpleNamespace(name2fixturedefs={"seed": [owner]}),
        iter_markers=lambda: [pytest.mark.pr_critical.mark],
        callspec=SimpleNamespace(params={"seed": 17}, indices={"seed": 0},
                                 _arg2scope={"seed": SimpleNamespace(value="module")}),
    )
    structural = collection_digest([item])
    expected = proof.semantic_digest([item])
    probes = [
        (owner, "argnames", ("other_dependency",)),
        (owner, "params", (19,)),
        (item.callspec, "indices", {"seed": 1}),
        (item.callspec, "_arg2scope", {"seed": SimpleNamespace(value="function")}),
    ]
    for target, attribute, replacement in probes:
        before = getattr(target, attribute)
        setattr(target, attribute, replacement)
        assert collection_digest([item]) == structural
        assert proof.semantic_digest([item]) != expected
        setattr(target, attribute, before)


@pytest.mark.parametrize("mode", ["same", "param", "marker-value", "marker-kwargs", "behavior"])
def test_real_pytest_detects_drift_despite_the_same_ids_and_marker_names(tmp_path, mode):
    source = Path(proof.__file__).resolve().parents[1]
    command = [sys.executable, "-B", "-m", proof.MODULE]
    checkout = tmp_path / "checkout"
    tests = checkout / "tests"
    tests.mkdir(parents=True)
    excluded = tests / "nonselected"
    excluded.mkdir()
    (excluded / "conftest.py").write_text(
        "def pytest_runtest_logreport(report):\n    pass\n", encoding="utf-8"
    )
    (excluded / "test_00_nonselected.py").write_text(
        "import builtins\nbuiltins.SCOPED_PROOF_PRELOADED = True\n", encoding="utf-8"
    )
    (tests / "test_selected.py").write_text(
        f'''import builtins
from pathlib import Path
import pytest

pytestmark = pytest.mark.pr_critical
preloaded = getattr(builtins, 'SCOPED_PROOF_PRELOADED', False)
mode = {mode!r}

@pytest.fixture
def seed(request):
    Path("fixture-was-started").write_text(str(request.param))
    if mode == "behavior" and not preloaded:
        return -request.param
    return request.param

@pytest.mark.parametrize("seed", [pytest.param(
    17 if mode != "param" or preloaded else 19, id="fixed",
    marks=pytest.mark.skipif(
        mode == "marker-value" and not preloaded,
        reason="same" if mode != "marker-kwargs" or preloaded else "difference",
    ),
)], indirect=True)
def test_current_inputs(seed):
    assert seed == 17
''',
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "-q"], cwd=checkout, check=True)
    subprocess.run(["git", "add", "tests"], cwd=checkout, check=True)
    out = tmp_path / "results"
    out.mkdir()
    module = "tests/test_selected.py"
    env = {**os.environ, "PYTHONPATH": str(source), "PYTHONHASHSEED": "0"}
    baseline = out / "full.json"
    full = subprocess.run([*command, "--arm", "full", "--out", str(baseline), module],
                          cwd=checkout, env=env, capture_output=True, text=True, timeout=30, check=False)
    assert full.returncode == 0, (full.stdout, full.stderr)
    sentinel = checkout / "fixture-was-started"
    assert sentinel.read_text() == "17"
    # Reset just this disposable coverage sentinel, no fixture/context state.
    sentinel.unlink()
    scoped_path = out / "scoped.json"
    narrow = subprocess.run([
        *command, "--arm", "scoped", "--out", str(scoped_path), "--baseline", str(baseline), module,
    ], cwd=checkout, env=env, capture_output=True, text=True, timeout=30, check=False)
    if mode == "same":
        assert narrow.returncode == 0, (narrow.stdout, narrow.stderr)
        proof.compare(json.loads(baseline.read_bytes()), json.loads(scoped_path.read_bytes()))
        assert sentinel.read_text() == "17"
    elif mode == "behavior":
        assert narrow.returncode != 0 and not scoped_path.exists()
        assert sentinel.read_text() == "17"
        assert "assert -17 == 17" in narrow.stdout
    else:
        assert narrow.returncode != 0 and not scoped_path.exists()
        assert not sentinel.exists()
        assert "Scoped semantic collection changed before fixture setup" in narrow.stdout


def test_a_matching_but_incomplete_executed_report_is_not_proof():
    arm = {"selection": {"nodes": ["tests/test_selected.py::test_current_inputs"]}, "events": []}
    with pytest.raises(ValueError, match="Incomplete"):
        proof.compare(arm, arm)


def test_local_pair_cannot_certify_a_new_skip_even_when_its_outcome_matches():
    node = "tests/test_selected.py::test_current_inputs"
    arm = {"selection": {"nodes": [node]}, "events": [
        ["phase", node, "setup", "skipped", False, "unplanned"],
        ["phase", node, "teardown", "passed", False, None],
    ]}
    with pytest.raises(ValueError, match="Unplanned skip"):
        proof.compare(arm, arm)


def test_existing_pytest_temp_directory_is_never_reused(tmp_path):
    existing = tmp_path / "full-tmp"
    existing.mkdir()
    witness = existing / "keep"
    witness.write_text("unchanged", encoding="utf-8")
    with pytest.raises(ValueError, match="requires new"):
        proof.run_arm("full", ("tests/test_selected.py",), tmp_path / "full.json")
    assert witness.read_text() == "unchanged"
