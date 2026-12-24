"""The selector audit must preserve everything pytest selected, including tools."""

import json
from types import SimpleNamespace

import pytest

from tools.pytest_telemetry import REQUIRED_SEEDS, require_seed
from tools.selector_collection import (
    CONSUMERS,
    CRITICAL_EARTH,
    EARTH,
    OUTCOME,
    PROVIDER,
    TOURNAMENT,
    UNMARKED_TOURNAMENT,
    Case,
    Selection,
    read_selection,
    require_default,
    require_domain,
    require_earth,
    require_same,
    require_storage,
    require_tools,
    validate,
)
from tools.verify_critical_matrix import NATIVE_PORTFOLIO_REQUIRED, critical_witness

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
    with pytest.raises(ValueError, match="ordered, reusable"):
        require_tools(path, [TOOL], iter([TEST, TOOL]), roots)
    with pytest.raises(ValueError):
        require_tools(path, [TEST], [TEST, TOOL], roots)
    with pytest.raises(ValueError):
        require_tools(path, [TOOL], [TEST], roots)
    with pytest.raises(ValueError):
        require_tools(path, [TOOL], [TEST, TOOL._replace(markers=("smoke",))], roots)


@pytest.mark.parametrize("rows", [
    None, {}, [], ["abc"], [{"abc": 1, "de": 2, "f": 3}], [[1, [], []]], [[True, [], []]],
    [[" ", [], []]], [["id", []]], [["id", [], [], []]], [["id", "seed", []]], [["id", [], "smoke"]],
    [["id", [False], []]], [["id", [], [""]]], [["id", [], {"smoke": True}]],
    [["id", [], []], ["id", ["different"], ["smoke"]]],
])
def test_json_cannot_coerce_malformed_cases_into_matching_signatures(rows):
    with pytest.raises(ValueError):
        read_selection(json.dumps(rows).encode())


def test_raw_log_must_be_one_utf8_selection():
    raw = json.dumps([TEST]).encode()
    assert read_selection(raw) == [TEST]
    with pytest.raises(TypeError):
        read_selection(None)
    for payload in (b"", b"warning\n" + raw, raw + raw, raw.decode().encode("utf-16")):
        with pytest.raises(ValueError):
            read_selection(payload)


def test_collection_skip_cannot_be_hidden_by_a_successful_pytest_exit():
    selection = Selection(reject_skips=True)
    selection.pytest_collectreport(SimpleNamespace(failed=False, skipped=True, nodeid="skipped.py"))
    selection.pytest_collectreport(SimpleNamespace(failed=False, skipped=False, nodeid="passed.py"))
    selection.pytest_sessionfinish(SimpleNamespace(items=[object()]), 0)
    with pytest.raises(ValueError):
        validate(selection.cases)


def test_standalone_collection_permits_platform_skips_but_never_failed_collectors():
    selection = Selection()
    selection.pytest_collectreport(SimpleNamespace(failed=False, skipped=True, nodeid="optional.py"))
    item = SimpleNamespace(nodeid=TEST.node_id, fixturenames=[], iter_markers=list)
    session = SimpleNamespace(items=[item])
    selection.pytest_sessionfinish(session, 0)
    assert validate(selection.cases) == [TEST.node_id]
    selection.pytest_collectreport(SimpleNamespace(failed=True, skipped=False, nodeid="broken.py"))
    selection.pytest_sessionfinish(session, 0)
    assert not selection.cases


def _reviewed_cases(*paths):
    return [Case(node, (REQUIRED_SEEDS[node],) if node in REQUIRED_SEEDS else (), ("pr_critical",))
            for node in sorted(critical_witness() | NATIVE_PORTFOLIO_REQUIRED)
            if not paths or node.partition("::")[0] in paths]


def _reject_non_reusable(reviewed):
    # A one-shot iterator previously exhausted itself during ID validation.
    unmarked = (case._replace(markers=()) for case in reviewed)
    unbound = (case._replace(fixtures=()) for case in reviewed)
    for invalid in (unmarked, unbound, set(reviewed)):
        with pytest.raises(ValueError, match="ordered, reusable"):
            require_default(invalid)


def test_linux_default_rejects_same_count_replacement_and_marker_demotion_in_both_runs():
    reviewed = _reviewed_cases()
    require_default([*reviewed, TEST])
    require_default(tuple(reviewed))
    _reject_non_reusable(reviewed)
    target = next(case for case in reviewed if case.node_id.startswith(CONSUMERS[-1] + "::"))
    others = [case for case in reviewed if case != target]
    for replacement in (TEST, target._replace(markers=("smoke",))):
        damaged = [*others, replacement]
        require_same("coordinated loss", damaged, damaged)
        with pytest.raises(ValueError):
            require_default(damaged)


def test_unmarked_config_cases_survive_an_implicit_marker_filter_on_both_runs():
    marked = _reviewed_cases(OUTCOME)
    config = [Case(TOURNAMENT + "::" + name, (), ()) for name in sorted(UNMARKED_TOURNAMENT)]
    assert len(marked) >= 3 and len(config) == 24
    require_domain([*marked, *config], marked)
    extra = Case(TOURNAMENT + "::test_added", (), ("pr_critical",))
    require_domain([*config, extra, *marked], [*marked, extra])
    swapped = extra._replace(markers=())
    for incomplete in (marked, [*marked, *config[1:], swapped], [*marked[1:], *config]):
        require_same("same implicit marker filter", incomplete, incomplete)
        with pytest.raises(ValueError):
            require_domain(incomplete, marked)


def test_even_matching_selections_cannot_hide_a_lost_seed():
    cases = _reviewed_cases(PROVIDER, *CONSUMERS)
    assert sum(case.node_id in REQUIRED_SEEDS for case in cases) == 18
    lost = [case._replace(fixtures=()) for case in cases]
    require_same("coordinated loss", lost, lost)
    with pytest.raises(ValueError, match="storage_fault_seed"):
        require_storage(lost, lost)


def test_each_shared_history_seed_must_still_resolve_on_its_reviewed_cases():
    assert len(REQUIRED_SEEDS) == 25
    assert REQUIRED_SEEDS.keys() <= critical_witness()
    for node, seed in REQUIRED_SEEDS.items():
        require_seed(node, ("tmp_path", seed, "additional_fixture"))
        with pytest.raises(ValueError, match=seed):
            require_seed(node, ("other_seed",))


def _modules(cases, paths):
    return [[case for case in cases if case.node_id.startswith(path + "::")] for path in paths]


def test_each_explicit_storage_module_matches_its_default_sequence_and_fixtures():
    paths = (PROVIDER, *CONSUMERS)
    cases = _reviewed_cases(*paths)
    assert len(cases) >= 33
    by_module = _modules(cases, paths)
    require_storage([case for group in reversed(by_module) for case in group], cases)
    for group in by_module:
        other = [case for case in cases if case not in group]
        first, second, *rest = group
        drift = first._replace(fixtures=("other_seed",))
        for altered in ([], [second, first, *rest], [drift, second, *rest], [second, *rest]):
            with pytest.raises(ValueError):
                require_storage([*other, *altered], cases)
    with pytest.raises(ValueError):
        require_storage([*cases, TEST], [*cases, TEST])


def test_earth_probe_preserves_all_17_marked_cases_even_before_root_expansion():
    cases = [Case(EARTH + "::" + name, (), ("pr_critical",)) for name in sorted(CRITICAL_EARTH)]
    assert len(cases) == 17
    require_earth(cases, [TEST], ["tests"])
    extra = Case(EARTH + "::test_added", (), ("pr_critical",))
    expanded = [extra, *reversed(cases)]
    require_earth(expanded, [TEST, *expanded], ["tests", "./tools/tests"])
    for replacement in (extra, cases[0]._replace(markers=("smoke",))):
        damaged = [replacement, *cases[1:]]
        observed = [TEST, *(case for case in damaged if "pr_critical" in case.markers)]
        with pytest.raises(ValueError):
            require_earth(damaged, observed, ["tests", "tools/tests"])
        with pytest.raises(ValueError):
            require_earth(damaged, [TEST], ["tests"])


def test_only_the_original_tests_root_can_omit_earth_from_the_default():
    for roots in (["tests", "./tools/tests"], ["tools/*"], ["tools"], ["."], [], ["tests", ""], "tests", None):
        with pytest.raises(ValueError):
            require_tools(EARTH, [TOOL], [TEST], roots)
    with pytest.raises(ValueError):
        require_tools(EARTH, [TOOL], [TEST, TOOL._replace(fixtures=())], ["tests"])
    with pytest.raises(ValueError):
        require_tools(EARTH, [TOOL._replace(node_id=EARTH)], [TEST], ["tests"])


@pytest.mark.parametrize("sentinel", sorted(NATIVE_PORTFOLIO_REQUIRED))
def test_native_portfolio_marker_demotion_cannot_certify_matching_collections(sentinel):
    reviewed = _reviewed_cases()
    target = next(case for case in reviewed if case.node_id == sentinel)
    other = [case for case in reviewed if case != target]
    for replacement in (TEST, target._replace(markers=("smoke",))):
        damaged = [*other, replacement]
        require_same("coordinated native sentinel loss", damaged, damaged)
        with pytest.raises(ValueError):
            require_default(damaged)
