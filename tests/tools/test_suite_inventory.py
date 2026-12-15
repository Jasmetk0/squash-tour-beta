"""Python dependencies and runtime role hints for the offline test inventory."""

from pathlib import Path

import pytest

from tools.suite_inventory.catalog import (
    module_cases,
    role_evidence,
    technology_hints,
)
from tools.suite_inventory.sources import Modules, closure, python_facts

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]


def test_python_edges_are_distinct_from_weak_and_runtime_references(tmp_path):
    path = "tests/test_native.py"
    source = tmp_path / path
    source.parent.mkdir()
    source.write_text(
        "from .helper import wrapper as helper\n"
        "from beta_engine import shared\n"
        "from beta_engine.absent import missing\n"
        "from importlib import import_module\n"
        "def test_real(request):\n"
        "    import_module('tools.dynamic')\n"
        "    import_module(variable)\n"
        "    request.getfixturevalue(storage)\n"
        "    config = ROOT / 'config' / 'case.json'\n"
        "    warning = 'alternate.py'\n"
        "    with pytest.raises(ValueError):\n"
        "        assert shared.real(helper())\n",
        encoding="utf-8",
    )
    paths = {
        path,
        "tests/helper.py",
        "src/beta_engine/shared.py",
        "config/case.json",
        "tools/dynamic.py",
        "scripts/alternate.py",
    }
    facts = python_facts(tmp_path, path, Modules(paths))
    assert facts["imports"] == ["src/beta_engine/shared.py", "tests/helper.py"]
    assert facts["references"] == ["config/case.json"]
    assert facts["possible_files"] == ["scripts/alternate.py"]
    assert facts["unresolved"] == ["beta_engine.absent"]
    assert facts["module_literals"] == ["tools/dynamic.py"]
    assert ["import_module", 7, ""] in facts["dynamic"]
    assert ["getfixturevalue", 8, ""] in facts["dynamic"]
    body = facts["contracts"]["test_real"]
    assert body["assertions"] == [12]
    assert body["raises"] == [11]
    assert body["possible_callees"] == [
        "src/beta_engine/shared.py::real",
        "tests/helper.py::wrapper",
    ]


def test_cycle_does_not_inflate_gen2_role_or_turn_weak_edges_into_imports():
    api = "src/beta_engine/main.py"
    gen2 = "src/beta_engine/experiment_gen2/runtime_l5.py"
    saved = "src/beta_engine/infrastructure/db/saved_v2_store.py"
    hypothetical = "tests/test_native_gen2.py"
    graph = {
        hypothetical: {"imports": [saved], "possible_files": [api]},
        saved: {"imports": [api]},
        api: {"imports": [gen2]},
        gen2: {"imports": [saved]},
    }
    assert closure(graph, hypothetical) == {api, gen2, saved}
    assert role_evidence(hypothetical, graph, set()) == {"C": [saved]}
    hints = technology_hints(graph[hypothetical], ["C"], "pytest")
    assert "Saved v2 persistence" in hints and "Gen II" not in hints
    graph[hypothetical]["references"] = [gen2, ".github/workflows/gen2-internal.yml"]
    assert set(role_evidence(hypothetical, graph, set())) == {"C", "F"}
    graph[hypothetical].pop("references")
    graph[hypothetical]["imports"] = [gen2]
    assert technology_hints(graph[hypothetical], ["A"], "pytest") == ["Gen II", "L5 or K-27 reference"]
    assert role_evidence(hypothetical, graph, {"long_season"}) == {
        "A": [gen2],
        "E": ["long_season"],
    }


def test_real_stock_opt_in_and_l5_have_separate_imports():
    path = "tests/api/test_saved_v2_long_seasons.py"
    wide = "tests/api/test_native_season_archive_wide.py"
    store = "src/beta_engine/infrastructure/db/saved_v2_store.py"
    l5 = "src/beta_engine/experiment_gen2/runtime_l5.py"
    l2 = "src/beta_engine/experiment_gen2/runtime_l2.py"
    index = Modules({path, wide, store, l5, l2})
    facts = python_facts(ROOT, path, index)
    assert set(facts["imports"]) == {wide, store}
    assert any(
        wide + "::test_two_closed_seasons_archive_compare_extend_and_restart" in call["targets"]
        for call in facts["test_calls"]
    )
    assert "A" not in role_evidence(path, {path: facts}, set())
    assert l2 in python_facts(ROOT, l5, index)["imports"]

    checker = "tools/gen2_controlled_bench/verify_evidence.py"
    facts = python_facts(ROOT, checker, Modules({checker, "tools/gen2_controlled_bench/matrix.py"}))
    assert not facts["contracts"]
    assert facts["unittest_declarations"]["EvidenceChecks.test_history_accumulator"]["raises"]
    row = module_cases(facts, [], [], checker)
    assert row["kind"] == "unittest declaration sites"
    assert all(c["definition"].startswith(checker + "::EvidenceChecks.test_") for c in row["cases"])


def test_restore_fstring_suffix_and_migration_helpers_remain_visible(tmp_path):
    path = "test_http.py"
    (tmp_path / path).write_text(
        'url = f"{base}/{revision}/restore"\n'
        'preview = f"{base}/{revision}/restore-preflight"\n'
        "_migrate()\n"
        "develop_and_recover()\n",
        encoding="utf-8",
    )
    graph = {path: python_facts(tmp_path, path, Modules({path}))}
    assert role_evidence(path, graph, set())["D"] == ["/restore", "/restore-preflight", "_migrate"]
