"""Fail closed on omissions from the supplemental W52 fixture checks."""

from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tools import run_w52_inputs as w52

pytestmark = pytest.mark.pr_critical
ROOT = Path(__file__).resolve().parents[2]


WORKFLOW = ".github/workflows/prealpha-w52-shared-input.yml"
QA = "python -m pytest -o addopts= -q --maxfail=1 tests/tools/test_w52_inputs.py"
RUN = 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"\npython -m tools.run_w52_inputs "$RUNNER_TEMP/w52-evidence"\n'


@pytest.fixture
def workflow():
    return yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)


def require_commands(job):
    assert job["if"] == "github.event_name != 'pull_request' || github.event.pull_request.draft == false"
    assert "continue-on-error" not in job and "defaults" not in job
    steps = [step for step in job["steps"] if step.get("run") in (QA, RUN)]
    assert [step["run"] for step in steps] == [QA, RUN]
    for step in steps:
        assert set(step) == {"name", "run", "env"}
    assert steps[0]["env"] == {"PYTHONPATH": "src:."}
    assert steps[1]["env"] == {
        "PYTHONPATH": "src:.:tests/api",
        "TEST_TELEMETRY_PR_HEAD": "${{ github.event.pull_request.head.sha || github.sha }}",
    }


def test_w52_gate_covers_the_providers_and_runs_the_two_whole_modules(workflow):
    events = workflow["on"]
    assert set(events) == {"pull_request", "workflow_dispatch"}
    assert set(events["pull_request"]) == {"types", "paths"}
    assert events["pull_request"]["types"] == ["opened", "synchronize", "reopened", "ready_for_review"]
    assert workflow["permissions"] == {"contents": "read"}
    paths = set(events["pull_request"]["paths"])
    assert {
        WORKFLOW, "tests/api/conftest.py", "tests/api/test_calendar_global_slots.py",
        "tests/support/sqlite_seed.py", "tests/api/test_checkpoint_decode_cpu_reuse.py",
        "tests/api/test_calendar_tour_flow.py", "tests/api/test_saved_revision_history_api.py",
        "tools/pytest_telemetry.py", "tools/run_w52_inputs.py", "tools/w52_inputs.json",
        "tests/conftest.py", "tests/tools/test_w52_inputs.py", ".github/requirements/fast-ci-linux.lock.txt",
    } == paths
    assert "defaults" not in workflow
    require_commands(workflow["jobs"]["consumers"])


@pytest.mark.parametrize("change", [
    {"if": "false"}, {"continue-on-error": "true"}, {"run": "echo " + RUN}, {"run": RUN + " || true"},
])
def test_a_disabled_or_masked_invocation_is_rejected(workflow, change):
    job = workflow["jobs"]["consumers"]
    target = next(step for step in job["steps"] if step.get("run") == RUN)
    target.update(change)
    with pytest.raises(AssertionError):
        require_commands(job)


def test_the_reviewed_w52_case_list():
    rows = w52.read_roster()
    assert [sum(node.startswith(module + "::") for node, _, _ in rows) for module in w52.MODULES] == [8, 38]
    assert sum(slots for _, slots, _ in rows) == 31
    assert sum(raw for _, _, raw in rows) == 23


@pytest.mark.parametrize("override", ["GLOBAL_SLOT_PREPARED_DATABASE", "GLOBAL_SLOT_CALENDAR"])
def test_supplied_data_or_clock_never_count_as_a_fresh_w52_run(tmp_path, monkeypatch, override):
    monkeypatch.setenv(override, "")
    target = tmp_path / "evidence"
    with pytest.raises(ValueError, match="prepare its own input"):
        w52.run(target)
    assert not target.exists()


def test_collection_rejects_hidden_cases_and_a_changed_fixture_with_the_same_id():
    expected = w52.read_roster()
    items = []
    for node, slots, raw in expected:
        names = ["prepared_slots"] if slots else []
        if raw:
            names.extend(["raw_checkpoint", "_checkpoint_input"])
        items.append(SimpleNamespace(nodeid=node, fixturenames=names))
    w52.validate_collection(items, expected)
    with pytest.raises(ValueError, match="case list"):
        w52.validate_collection(items[1:], expected)
    items[0].fixturenames.clear()
    with pytest.raises(ValueError, match="fixture bindings"):
        w52.validate_collection(items, expected)


def events_for(roster):
    yield {"kind": "selection", "node_ids": [row[0] for row in roster]}
    for name, owner in w52.expected_setups(roster).elements():
        path, scope = w52.INPUTS[name]
        yield {
            "kind": "fixture_setup", "fixture": f"{path}:23::{name}",
            "scope": scope, "owner_node_id": owner,
        }
    for node, _, _ in roster:
        for phase in ("setup", "call", "teardown"):
            yield {"kind": "phase", "node_id": node, "phase": phase, "outcome": "passed", "xfail": False}


@pytest.mark.parametrize(("index", "change"), [
    (0, {"node_ids": []}),
    (1, {"fixture": "other.py:23::prepared_slots_w52"}),
    (2, {"scope": "function"}),
    (3, {"owner_node_id": ""}),
    (4, {"owner_node_id": "another case"}),
    (-3, {"node_id": "another case"}),
    (-2, {"outcome": "skipped"}),
    (-2, {"xfail": True}),
    (-1, {"outcome": "failed"}),
    (-1, {"kind": "unexpected"}),
])
def test_reject_a_changed_execution_even_at_the_same_size(index, change):
    rows = w52.read_roster()
    events = list(events_for(rows))
    w52.verify_run(iter(events), rows)
    events[index].update(change)
    with pytest.raises(ValueError):
        w52.verify_run(iter(events), rows)


@pytest.mark.parametrize("index", [0, 1, 3, 4, -3, -2, -1])
def test_a_missing_or_repeated_selection_setup_or_phase_cannot_be_credited(index):
    rows = w52.read_roster()
    events = list(events_for(rows))
    record = events.pop(index)
    with pytest.raises(ValueError):
        w52.verify_run(iter(events), rows)
    with pytest.raises(ValueError):
        w52.verify_run(iter([*events, record, record]), rows)
