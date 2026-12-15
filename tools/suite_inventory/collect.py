"""Inspect resolved pytest nodes in a child process rooted at the audited checkout."""

from __future__ import annotations

import ast
import inspect
import json
import sys
import textwrap
from contextlib import redirect_stdout
from functools import cache
from io import StringIO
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


def fixture_token(name: ast.expr) -> tuple[str, str] | None:
    if isinstance(name, ast.Constant) and isinstance(name.value, str):
        return "literal", name.value
    if isinstance(name, ast.Name):
        return "parameter", name.id
    return None


def fixture_argument(node: ast.AST) -> tuple[str, str] | None:
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return None
    if node.func.attr != "getfixturevalue" or not node.args:
        return None
    return fixture_token(node.args[0])


@cache
def requested_names(function) -> list[tuple[str, str]]:
    """Keep dynamic candidates separate. Branch conditions have not run."""
    function = inspect.unwrap(function)
    if "getfixturevalue" not in function.__code__.co_names:
        return []
    tree = ast.parse(textwrap.dedent(inspect.getsource(function)))
    return [request for node in ast.walk(tree) if (request := fixture_argument(node))]


def possible_names(functions, parameters):
    for function in functions:
        for kind, token in requested_names(function):
            name = parameters.get(token) if kind == "parameter" else token
            if isinstance(name, str):
                yield name


class Collection:
    def __init__(self) -> None:
        self.nodes = []
        self.providers = {}
        self.skipped = []
        self.deselected = []

    def has_full_selection(self) -> bool:
        # Skipped collectors are reported separately for validation by the parent.
        return bool(self.nodes) and not self.deselected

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
        for name in possible_names(functions, parameters):
            definitions = item.session._fixturemanager.getfixturedefs(name, item)
            # The branch may never be taken. Preserve unresolved requests.
            requests[name] = self.provider(definitions[-1]) if definitions else "@unresolved"
        return requests

    def bindings(self, item) -> tuple[dict, list]:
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
        return bindings, functions

    def describe(self, item) -> dict:
        bindings, functions = self.bindings(item)
        path, symbol = location(item.obj)
        params = item.callspec.params if hasattr(item, "callspec") else {}
        dynamic = self.possible_requests(item, functions, params)
        return {
            "id": item.nodeid,
            "definition": path + "::" + symbol,
            "marks": sorted({mark.name for mark in item.iter_markers()}),
            "parameters": sorted(params),
            "arguments": list(item._fixtureinfo.argnames),
            "fixtures": bindings,
            **({"possible_fixtures": dynamic} if dynamic else {}),
        }


def calendar_plan() -> dict:
    # This pinned plan builds selectors in loops. Consume its actual component map
    # without invoking the runners or attempting to reproduce its rules.
    from tools.release_calendar_plan import COMPONENTS

    fields = ("kind", "selectors", "row_id", "source_paths", "restart_kind", "collect_only")
    return {name: {key: spec[key] for key in fields if key in spec} for name, spec in COMPONENTS.items()}


def collect(roots: list[str]) -> dict:
    plugin = Collection()
    result = pytest.main(["--collect-only", "-q", *roots], plugins=[plugin])
    if result != pytest.ExitCode.OK or not plugin.has_full_selection():
        raise ValueError(f"Incomplete pytest inventory ({result}, {len(plugin.deselected)} deselected)")
    return {
        "pytest": pytest.__version__,
        "nodes": plugin.nodes,
        "providers": plugin.providers,
        "skipped_collectors": plugin.skipped,
        "calendar_plan": calendar_plan(),
    }


def collect_to_stdout(roots: list[str]) -> None:
    # Keep pytest's progress stream separate from the machine-readable output.
    # Only the parent creates files. No output filename crosses this boundary.
    log = StringIO()
    try:
        with redirect_stdout(log):
            report = collect(roots)
    except Exception:
        print(log.getvalue()[-4096:], file=sys.stderr)
        raise
    json.dump(report, sys.stdout)


if __name__ == "__main__":
    collect_to_stdout(sys.argv[1:])
