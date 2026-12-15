"""Keep actual collected cases distinct from dynamic candidates, adapters and mock sites."""

import pytest

from tools.suite_inventory.__main__ import (
    case_details,
)
from tools.suite_inventory.catalog import (
    critical_nodes,
    index_pytest,
    index_vitest,
    overlap,
)
from tools.suite_inventory.collect import Collection, requested_names
from tools.suite_inventory.sources import Modules, web_facts

pytestmark = pytest.mark.pr_critical


def test_dynamic_requests_are_candidates_only(request):
    def function(request, storage):
        if request:
            request.getfixturevalue("tmp_path")
        return request.getfixturevalue(storage)

    assert set(requested_names(function)) == {("parameter", "storage"), ("literal", "tmp_path")}
    names = Collection().possible_requests(request.node, [function], {"storage": "missing_provider"})
    assert names == {"tmp_path": "@_pytest.tmpdir::tmp_path", "missing_provider": "@unresolved"}


def test_collected_identity_stays_with_adapter_and_distinct_fixture_paths():
    adapter = "tests/test_adapter.py"
    original = "tests/helper.py"
    outside = "tools/tests/test_other.py"
    body = {"body_sha256": "same"}
    graph = {
        adapter: {"imports": []},
        original: {"imports": [], "contracts": {"test_one": body, "test_old": body}},
        outside: {"imports": [], "contracts": {"test_two": body}},
    }
    a = {
        "id": adapter + "::test_one[p]",
        "definition": original + "::test_one",
        "fixtures": {"seed": "tests/conftest.py::seed", "request": "@request"},
        "possible_fixtures": {"variant": "tests/legacy.py::variant"},
        "marks": ["pr_critical"],
    }
    b = {
        "id": outside + "::test_two",
        "definition": outside + "::test_two",
        "fixtures": {},
        "marks": ["pr_critical"],
    }
    data = {"nodes": [a, b], "skipped_collectors": [], "calendar_plan": {"first": {"selectors": [a["id"]]}}}
    modules = index_pytest(data, graph, ["tests"])
    assert graph[adapter]["definitions"] == [original]
    assert graph[adapter]["fixtures"] == ["tests/conftest.py"]
    assert graph[adapter]["possible_fixtures"] == ["tests/legacy.py"]
    record = {
        "revision": {"sha": "abc"},
        "modules": {adapter: {"kind": "pytest", "cases": [a]}},
        "graph": graph,
        "fixtures": {"tests/conftest.py::seed": {"scope": "module"}},
        "calendar_plan": data["calendar_plan"],
    }
    query = case_details(record, a["id"])
    assert query["contract"] == body and query["providers"] == record["fixtures"]
    assert query["calendar_components"] == ["first"]
    with pytest.raises(ValueError, match="No collected case"):
        case_details(record, a["id"] + "-unknown")
    assert critical_nodes(modules, graph) == {adapter: [a["id"]]}
    report = overlap(graph, data)
    assert report["uncollected_definitions"] == [original + "::test_old"]
    assert report["repeated_bodies"] == {"same": [a["definition"], b["definition"]]}
    assert report["proven_redundant"] == []
    with pytest.raises(ValueError, match="Duplicate"):
        index_pytest({**data, "nodes": [a, a]}, graph, ["tests"])
    with pytest.raises(ValueError, match="Skipped collectors"):
        index_pytest({**data, "skipped_collectors": [outside]}, graph, ["tests"])
    with pytest.raises(ValueError, match="uncollected selectors"):
        index_pytest({**data, "nodes": [b]}, graph, ["tests"])


def test_web_mock_and_source_read_are_separate_evidence():
    path = "web/src/route.test.ts"
    tracked = {path, "web/src/route.tsx", "web/src/api/index.ts", "docs/manual.md"}
    record = {
        "edges": [
            ["import", "./route"],
            ["mock", "./api"],
            ["dynamic-import", "./absent"],
            ["import", "vitest"],
        ],
        "assertions": [8],
        "mocks": [3],
        "dynamic": [["import.meta.glob", 5]],
        "tests": [],
        "files": ["../docs/manual.md"],
    }
    facts = web_facts(path, record, Modules(tracked))
    assert facts["imports"] == ["web/src/route.tsx"]
    assert facts["mock_targets"] == ["web/src/api/index.ts"]
    assert facts["unresolved"] == ["./absent"]
    assert facts["references"] == ["docs/manual.md"]
    row = {
        "file": "/project/web/src/route.test.ts",
        "name": "route > one",
        "location": {"line": 7, "column": 1},
    }
    assert index_vitest([row], "/project/web", tracked)[path][0]["location"] == row["location"]
    collision = index_vitest([row, row], "/project/web", tracked)
    assert [case["ordinal"] for case in collision[path]] == [1, 2]
    record = {
        "revision": {"sha": "abc"},
        "modules": {path: {"kind": "vitest", "cases": collision[path]}},
        "graph": {path: facts},
    }
    assert case_details(record, path + "::2")["case"]["ordinal"] == 2
    with pytest.raises(ValueError, match="Missing Vitest"):
        index_vitest([{**row, "location": None}], "/project/web", tracked)
    with pytest.raises(ValueError, match="Untracked"):
        index_vitest([row], "/project/web", set())
