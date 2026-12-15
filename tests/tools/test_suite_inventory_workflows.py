"""Keep triggers, command references and actual dispatch distinct in the inventory."""

import pytest

from tools.suite_inventory.__main__ import (
    shell_references,
)
from tools.suite_inventory.catalog import (
    collection_sites,
)
from tools.suite_inventory.workflows import (
    command_index,
    commands,
    describe_workflow,
    kind,
    watches,
)

pytestmark = pytest.mark.pr_critical


def test_pr_paths_commands_and_dynamic_selection_are_independent():
    watched = "tests/api/test_a.py"
    invoked = "tests/api/test_b.py"
    other = "tests/api/test_c.py"
    paths = {watched, invoked, other}
    workflows = {
        "workflow": describe_workflow(
            """
name: Probe
on:
  pull_request:
    paths: ['tests/**/test_a.py', 'tests/a?.py']
jobs:
  backend:
    runs-on: ubuntu-latest
    strategy:
      matrix:
        width: [52, 80]
    steps:
      - if: "matrix.width == 52"
        run: |
          echo tests/api/test_c.py
          python -m pytest tests/api/test_b.py -k subset
      - run: pytest -m "not long_season"
""",
            paths,
        )
    }
    watches_by_path = watches(workflows, paths)
    assert watches_by_path[watched] == {"workflow": ["tests/**/test_a.py"]}
    assert workflows["workflow"]["unindexed_paths"] == ["tests/a?.py"]
    assert not watches_by_path[invoked]
    assert command_index(workflows)[watched] == []
    assert command_index(workflows)[invoked][0]["kind"] == "pytest"
    assert command_index(workflows)[other][0]["kind"] == "reference"
    assert collection_sites(workflows)[0]["step"] == 2
    job = workflows["workflow"]["jobs"]["backend"]
    assert job["strategy"]["matrix"]["width"] == ["52", "80"]
    assert job["steps"][0]["if"] == "matrix.width == 52"
    assert job["steps"][0]["commands"][0]["line"].endswith("-k subset")
    with pytest.raises(ValueError, match="Duplicate YAML"):
        describe_workflow("on: push\non: pull_request\njobs: {}", set())


def test_embedded_pytest_collection_is_separate_from_parameterized_selector_strings():
    path = "tests/test_legacy.py"
    run = (
        'case = "tests/test_legacy.py"\n'
        'subprocess.run([sys.executable, "-m", "pytest", "--collect-only", case])\n'
        "result = pytest.main([case])\n"
    )
    collect, actual, reference = commands(run, {}, {path})
    assert collect["kind"] == actual["kind"] == "embedded pytest"
    assert collect["collect_only_hint"] and not actual["collect_only_hint"]
    assert collect["paths"] == actual["paths"] == []
    assert reference["kind"] == "reference" and reference["paths"] == [path]


def test_literal_shell_suffixes_and_workflow_command_precedence():
    assert shell_references("python tools/a.b.py --file=tool.mjs.old " + "x" * 4096) == {"a.b.py", "tool.mjs"}
    assert kind("pytest tests") == "pytest"
    assert kind("echo pytest tests") is None
    assert kind("if python3 -m pytest tests") == "pytest"
    assert kind("python -m pytest.main([])") == "embedded pytest"
    assert kind("node --test scripts/test.mjs") == "node:test"
    steps = describe_workflow(
        "on: push\njobs:\n  probe:\n    steps:\n      - run: |\n"
        "          if true\n          foo*)\n          if SECRET\n          python -m pytest tests\n",
        set(),
    )
    assert steps["jobs"]["probe"]["steps"][0]["guard_hints"] == ["if true", "foo*)"]
