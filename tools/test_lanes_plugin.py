"""pytest side of tools/run_test_lanes.py: exact selection and outcome evidence."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

import pytest

_RESULTS = {}
_RANK = {"passed": 0, "skipped": 1, "failed": 2}
_CHECKOUT = {"state": None, "file": None, "changes": []}


def digest(node_ids):
    return hashlib.sha256("\n".join(sorted(node_ids)).encode()).hexdigest()


def manifest(expected, selected):
    """The format that tools/diagnostics/check_test_partition.py verifies."""
    return {"all": expected["all"], "all_digest": expected["all_digest"],
            "shard": expected["shard"], "shards": expected["shards"], "selected": len(selected),
            "selected_digest": digest(selected), "selected_ids": sorted(selected)}


@pytest.hookimpl(trylast=True)
def pytest_collection_finish(session):
    selected = [item.nodeid for item in session.items]
    if "TEST_LANES_COLLECTION" in os.environ:
        Path(os.environ["TEST_LANES_COLLECTION"]).write_text(json.dumps(selected), encoding="utf-8")
        return
    expected = json.loads(Path(os.environ["TEST_LANES_EXPECTED"]).read_text(encoding="utf-8"))
    if sorted(selected) != sorted(expected["expected"]) or not selected:
        missing = sorted(set(expected["expected"]) - set(selected))[:5]
        extra = sorted(set(selected) - set(expected["expected"]))[:5]
        raise pytest.UsageError(f"The lane differs from the complete collection: missing {missing}, extra {extra}")
    Path(os.environ["TEST_LANES_MANIFEST"]).write_text(
        json.dumps(manifest(expected, selected)), encoding="utf-8")


def checkout_state():
    # Ignored files count as well: the default database is one of them. Python's
    # caches do not. Several lanes ask at once, so nobody may lock the index.
    status = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all", "--ignored=matching"],
        text=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    return "\n".join(line for line in status.splitlines()
                     if not line.endswith(("__pycache__/", ".pyc", ".pytest_cache/")))


def note_checkout_changes(following):
    """Name the test file that changed the checkout, because every later test reads it."""
    if following == _CHECKOUT["file"]:
        return
    state = checkout_state()
    if _CHECKOUT["file"] is not None and state != _CHECKOUT["state"]:
        changed = sorted(set(state.splitlines()) ^ set(_CHECKOUT["state"].splitlines()))
        _CHECKOUT["changes"].append(f"{_CHECKOUT['file']}: {changed}")
    _CHECKOUT.update(state=state, file=following)
    # tools/run_test_lanes.py attributes the memory it samples to this file.
    Path(os.environ["TEST_LANES_MANIFEST"]).with_name("current").write_text(following or "", encoding="utf-8")


def pytest_runtest_logstart(nodeid, location):
    if "TEST_LANES_MANIFEST" in os.environ:
        note_checkout_changes(nodeid.split("::", 1)[0])


def pytest_runtest_logreport(report):
    """Keep the worst outcome of a test's phases and subtests under its own identity."""
    if report.when == "call" or report.outcome != "passed":
        current = _RESULTS.get(report.nodeid, "passed")
        _RESULTS[report.nodeid] = max(current, report.outcome, key=_RANK.__getitem__)


@pytest.hookimpl(tryfirst=True)
def pytest_sessionfinish(session):
    path = Path(os.environ.get("TEST_LANES_MANIFEST", ""))
    if path.is_file():
        data = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**data, "results": _RESULTS}), encoding="utf-8")
    if _CHECKOUT["file"] is not None:
        note_checkout_changes(None)
        if _CHECKOUT["changes"]:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter):
    # Lanes share the checkout, so a neighbour's change can appear here as well.
    for change in _CHECKOUT["changes"]:
        terminalreporter.write_line(f"CHECKOUT CHANGED while this lane ran {change}", red=True)
