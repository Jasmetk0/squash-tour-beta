"""The selector audit must preserve everything pytest selected, including tools."""

import json
from types import SimpleNamespace

import pytest

from tools.selector_collection import (
    Case,
    Selection,
    read_selection,
    require_same,
    require_tools,
    validate,
)

pytestmark = pytest.mark.pr_critical

TEST = Case("tests/api/test_flow.py::test_restore", ("tmp_path", "seed"), ("pr_critical",))
TOOL = Case("tools/tests/test_audit_earth_packages.py::test_complete_fixture_is_read_only",
            ("tmp_path",), ("pr_critical",))


def test_finish_records_all_paths_and_order_without_exposing_fixture_values():
    def item(case):
        return SimpleNamespace(
            nodeid=case.node_id, fixturenames=list(case.fixtures),
            iter_markers=lambda: [SimpleNamespace(name=name) for name in case.markers],
        )

    cases = [TEST, TOOL, Case("extra/test_added.py::test_one[ž\nline]", (), ())]
    session = SimpleNamespace(items=[item(case) for case in cases])
    selection = Selection()
    selection.pytest_sessionfinish(session, 0)
    assert selection.cases == cases
    assert validate(selection.cases) == [case.node_id for case in cases]
    require_same("round trip", cases, read_selection(json.dumps(selection.cases)))


@pytest.mark.parametrize("candidate", [
    [], [TEST], [TOOL, TEST], [TEST, TOOL, TOOL], [TEST, TOOL, TEST._replace(node_id="new")],
    [TEST, TOOL._replace(node_id="tools/tests/new.py::test_added")],
    [TEST, TOOL._replace(node_id="")], [TEST, TOOL._replace(markers=("smoke",))],
    [TEST._replace(fixtures=("tmp_path", "other_seed")), TOOL],
    [TEST._replace(fixtures=("seed", "tmp_path")), TOOL],
])
def test_comparison_rejects_reductions_replacements_ambiguity_and_fixture_drift(candidate):
    with pytest.raises(ValueError):
        require_same("mixed PR", [TEST, TOOL], candidate)


@pytest.mark.parametrize("status", [1, 2, 3, 4, 5])
def test_nonzero_pytest_exit_never_supplies_a_selection(status):
    selection = Selection()
    selection.pytest_sessionfinish(SimpleNamespace(items=[object()]), status)
    assert selection.cases == []
    with pytest.raises(ValueError):
        validate(selection.cases)


def test_tools_cannot_disappear_from_both_default_selections_after_root_expansion():
    path = TOOL.node_id.split("::")[0]
    roots = ["tests", "tools/tests"]
    require_tools(path, [TOOL], [TEST], ["tests"])
    require_tools(path, [TOOL], [TEST, TOOL], roots)
    with pytest.raises(ValueError):
        require_tools(path, [TEST], [TEST, TOOL], roots)
    with pytest.raises(ValueError):
        require_tools(path, [TOOL], [TEST], roots)
    with pytest.raises(ValueError):
        require_tools(path, [TOOL], [TEST, TOOL._replace(markers=("smoke",))], roots)
