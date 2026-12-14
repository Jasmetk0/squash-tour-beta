"""Inspect resolved pytest nodes in a child process rooted at the audited checkout."""

from __future__ import annotations

import ast
import inspect
import json
import sys
import textwrap
from functools import cache
from pathlib import Path

import pytest


def location(value) -> tuple[str, str]:
    function = inspect.unwrap(value)
    module = function.__module__
    name = function.__qualname__
    path = Path(function.__code__.co_filename).resolve()
    if path.is_relative_to(Path.cwd()):
        return path.relative_to(Path.cwd()).as_posix(), name
    # Use portable identities for built-ins. Never record machine-specific paths.
    return "@" + module, name


@cache
def requested_names(function) -> list[tuple[str, str]]:
    """Keep dynamic candidates separate. Branch conditions have not run."""
    function = inspect.unwrap(function)
    if "getfixturevalue" not in function.__code__.co_names:
        return []
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    result = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "getfixturevalue" or not node.args:
            continue
        name = node.args[0]
        if isinstance(name, ast.Constant) and isinstance(name.value, str):
            result.append(("literal", name.value))
        elif isinstance(name, ast.Name):
            result.append(("parameter", name.id))
    return result


class Collection:
    def __init__(self) -> None:
        self.nodes = []
        self.providers = {}
        self.skipped = []
        self.deselected = []

    def pytest_collectreport(self, report):
        if report.skipped:
            self.skipped.append(report.nodeid)

    def pytest_deselected(self, items):
        self.deselected.extend(item.nodeid for item in items)

    def pytest_collection_finish(self, session):
        for item in session.items:
            self.nodes.append(self.describe(item))

    def provider(self, definition):
        path, symbol = location(definition.func)
        key = path + "::" + symbol
        record = {"scope": definition.scope, "requires": list(definition.argnames)}
        if self.providers.setdefault(key, record) != record:
            raise ValueError(f"Ambiguous fixture scope for {key}")
        return key

    def possible_requests(self, item, functions, parameters):
        requests = {}
        for function in functions:
            for kind, token in requested_names(function):
                name = parameters.get(token) if kind == "parameter" else token
                if isinstance(name, str):
                    definitions = item.session._fixturemanager.getfixturedefs(name, item)
                    # The branch may never be taken. Preserve the unresolved
                    # request so a reviewer can check the actual runtime path.
                    requests[name] = self.provider(definitions[-1]) if definitions else "@unresolved"
        return requests

    def describe(self, item) -> dict:
        bindings = {}
        functions = [item.obj]
        # Fixture definitions are pytest-internal. Fail on an incompatible API,
        # don't silently replace resolved fixture bindings with function arguments.
        fixture_info = item._fixtureinfo
        for name in sorted(set(item.fixturenames)):
            definitions = fixture_info.name2fixturedefs.get(name)
            if not definitions:
                if name != "request":
                    raise ValueError(f"Unknown fixture {name} for {item.nodeid}")
                bindings[name] = "@request"
                continue
            provider = definitions[-1]
            functions.append(provider.func)
            bindings[name] = self.provider(provider)
        path, symbol = location(item.obj)
        params = item.callspec.params if hasattr(item, "callspec") else {}
        dynamic = self.possible_requests(item, functions, params)
        return {
            "id": item.nodeid,
            "definition": path + "::" + symbol,
            "marks": sorted({mark.name for mark in item.iter_markers()}),
            "parameters": sorted(params),
            "arguments": list(fixture_info.argnames),
            "fixtures": bindings,
            **({"possible_fixtures": dynamic} if dynamic else {}),
        }


def collect(roots: list[str]) -> dict:
    plugin = Collection()
    result = pytest.main(["--collect-only", "-q", *roots], plugins=[plugin])
    if result != pytest.ExitCode.OK or not plugin.nodes or plugin.deselected:
        raise ValueError(f"Incomplete pytest inventory ({result}, {len(plugin.deselected)} deselected)")
    # This pinned plan builds selectors in loops. Consume its actual component map
    # without invoking the runners or attempting to reproduce its rules.
    from tools.release_calendar_plan import COMPONENTS

    fields = ("kind", "selectors", "row_id", "source_paths", "restart_kind", "collect_only")
    return {
        "pytest": pytest.__version__,
        "nodes": plugin.nodes,
        "providers": plugin.providers,
        "skipped_collectors": plugin.skipped,
        "calendar_plan": {
            name: {key: spec[key] for key in fields if key in spec} for name, spec in COMPONENTS.items()
        },
    }


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(collect(sys.argv[2:])), encoding="utf-8")
