"""Record complete pytest selections for the disposable selector audit."""

from __future__ import annotations

import json
import sys
from contextlib import redirect_stdout
from io import StringIO
from typing import NamedTuple

import pytest


class Case(NamedTuple):
    node_id: str
    fixtures: tuple[str, ...]
    markers: tuple[str, ...]


def signature(item) -> Case:
    """Retain resolved names in order. Never serialize fixture values."""
    return Case(item.nodeid, tuple(item.fixturenames), tuple(mark.name for mark in item.iter_markers()))


class Selection:
    def __init__(self):
        self.cases = []

    def pytest_sessionfinish(self, session, exitstatus):
        if exitstatus == 0:
            self.cases = [signature(item) for item in session.items]


def validate(cases):
    nodes = [case.node_id for case in cases]
    if not nodes or len(set(nodes)) != len(nodes) or any(not node for node in nodes):
        raise ValueError("Expected distinct non-empty node IDs")
    return nodes


def read_selection(payload):
    rows = json.loads(payload)
    cases = [Case(node, tuple(fixtures), tuple(markers)) for node, fixtures, markers in rows]
    validate(cases)
    return cases


def require_same(label, reference, candidate):
    old = validate(reference)
    new = validate(candidate)
    if reference == candidate:
        return
    missing, extra = sorted(set(old) - set(new)), sorted(set(new) - set(old))
    first = next((a.node_id for a, b in zip(reference, candidate) if a != b), "length")
    raise ValueError(
        f"{label} changed cases, order, fixtures or markers at {first}. "
        f"Missing {len(missing)} cases {missing[:5]}, unexpected {len(extra)} cases {extra[:5]}"
    )


def require_tools(path, explicit, critical, roots):
    """Check explicit tools before and after the default test root expansion."""
    prefix = path + "::"
    validate(explicit)
    if not all(case.node_id.startswith(prefix) for case in explicit):
        raise ValueError("Tools selection did not match the requested module")
    if "tools/tests" in roots:
        expected = [case for case in explicit if "pr_critical" in case.markers]
        observed = [case for case in critical if case.node_id.startswith(prefix)]
        require_same("Tools in default critical collection", expected, observed)


def main(selectors):
    selection = Selection()
    # JSON comes from pytest items, independent of paths and terminal formatting.
    with redirect_stdout(StringIO()) as report:
        status = pytest.main(["-o", "addopts=", "--collect-only", "-q", *selectors], plugins=[selection])
    if status != 0:
        print(report.getvalue(), file=sys.stderr)
        return int(status)
    validate(selection.cases)
    print(json.dumps(selection.cases, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
