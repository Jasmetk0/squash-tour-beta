"""Static dependency edges and review anchors. No test selection or source execution."""

from __future__ import annotations

import ast
import posixpath
import re
from collections import defaultdict
from hashlib import sha256
from importlib.util import resolve_name
from pathlib import Path, PurePosixPath


def module_name(path: str) -> str:
    return path.removeprefix("src/").removesuffix(".py").removesuffix("/__init__").replace("/", ".")


class Modules:
    """Index only tracked modules. Unambiguous bare imports cover older pytest helpers."""

    def __init__(self, tracked: set[str]):
        self.tracked = tracked
        self.names = {}
        self.bare = defaultdict(list)
        self.basenames = defaultdict(list)
        for path in sorted(tracked):
            self.basenames[PurePosixPath(path).name].append(path)
            if path.endswith(".py"):
                self.names[module_name(path)] = path
                self.bare[PurePosixPath(path).stem].append(path)

    def resolve(self, owner: str, name: str) -> str | None:
        if name in self.names:
            return self.names[name]
        local = str(PurePosixPath(owner).parent / (name + ".py"))
        if local in self.tracked:
            return local
        if name.startswith("test_") and len(self.bare[name]) == 1:
            return self.bare[name][0]
        return None

    def base(self, path: str, node: ast.ImportFrom) -> str:
        base = node.module or ""
        if node.level:
            package = module_name(path)
            if not path.endswith("/__init__.py"):
                package = package.rpartition(".")[0]
            base = resolve_name("." * node.level + base, package)
        return base

    def imports(self, path: str, node: ast.Import | ast.ImportFrom):
        if isinstance(node, ast.Import):
            return [alias.name for alias in node.names]
        base = self.base(path, node)
        # From may bind a module, an exported symbol, or both via __init__.
        children = [base + "." + alias.name for alias in node.names]
        resolved = [name for name in children if name in self.names]
        if base in self.names or len(resolved) != len(children):
            resolved.append(base)
        return resolved

    def symbols(self, path: str, tree: ast.Module) -> dict:
        """Simple top-level names only. Locals and monkeypatching may shadow them."""
        bindings = {}
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bindings[node.name] = path + "::" + node.name
            elif isinstance(node, ast.ImportFrom):
                base = self.base(path, node)
                for alias in node.names:
                    if child := self.resolve(path, base + "." + alias.name):
                        bindings[alias.asname or alias.name] = child
                    elif origin := self.resolve(path, base):
                        bindings[alias.asname or alias.name] = origin + "::" + alias.name
            elif isinstance(node, ast.Import):
                for alias in node.names:
                    if origin := self.resolve(path, alias.name):
                        bindings[alias.asname or alias.name] = origin
        return bindings

    def candidates(self, values: set[str]) -> set[str]:
        """Unique repository basenames are weak leads for paths built at runtime."""
        return {
            self.basenames[v][0]
            for v in values
            if v.endswith((".py", ".ts", ".tsx", ".mjs", ".yml", ".cpp", ".hpp"))
            and len(self.basenames.get(v, [])) == 1
        }

    def web(self, owner: str, name: str) -> str | None:
        candidate = posixpath.normpath(posixpath.join(posixpath.dirname(owner), name.split("?")[0]))
        for suffix in ("", ".ts", ".tsx", "/index.ts", "/index.tsx"):
            if candidate + suffix in self.tracked:
                return candidate + suffix
        return None


def call_name(node: ast.Call) -> str:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return ""


def anchors(nodes: list[ast.AST]) -> dict:
    assertions = [node.lineno for node in nodes if isinstance(node, ast.Assert)]
    raises = [
        node.lineno
        for node in nodes
        if isinstance(node, ast.Call) and call_name(node) in {"raises", "assertRaises", "assertRaisesRegex"}
    ]
    return {"assertions": sorted(assertions), "raises": sorted(raises)}


def possible_callees(nodes: list[ast.AST], bindings: dict) -> list[str]:
    result = set()
    for node in nodes:
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name) and node.func.id in bindings:
            result.add(bindings[node.func.id])
        elif (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and (module := bindings.get(node.func.value.id))
        ):
            result.add(module + ("." if "::" in module else "::") + node.func.attr)
    return sorted(result)


def contracts(tree: ast.Module, bindings: dict) -> dict:
    """Body hashes are only comparison leads. Fixtures, bindings and inputs can differ."""
    declarations = {}

    def visit(body: list[ast.stmt], prefix: str = ""):
        for node in body:
            if isinstance(node, ast.ClassDef):
                visit(node.body, prefix + node.name + ".")
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                syntax = ast.dump(ast.Module(body=node.body, type_ignores=[]))
                nodes = list(ast.walk(node))
                declarations[prefix + node.name] = {
                    "line": node.lineno,
                    "body_sha256": sha256(syntax.encode()).hexdigest(),
                    "decorators": [d.lineno for d in node.decorator_list],
                    "possible_callees": possible_callees(nodes, bindings),
                    **anchors(nodes),
                }

    visit(tree.body)
    return declarations


def literal(node: ast.AST) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def joined_path(node: ast.BinOp) -> str:
    """Resolve the literal tail of ROOT / 'scripts' / 'driver.py' without eval."""
    parts = []
    while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and literal(node.right):
        parts.append(literal(node.right))
        node = node.left
    return "/".join(reversed(parts))


def python_links(path: str, index: Modules, nodes: list[ast.AST], values: set[str]) -> dict:
    imports, external, unresolved, references = set(), set(), set(), set()
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            for name in index.imports(path, node):
                if resolved := index.resolve(path, name):
                    imports.add(resolved)
                elif name.startswith(("beta_engine.", "tools.", "tests.", "test_", "scripts.")):
                    unresolved.add(name)
                else:
                    external.add(name.partition(".")[0])
        value = joined_path(node) if isinstance(node, ast.BinOp) else literal(node)
        if value and value in index.tracked:
            references.add(value)
    return {
        "imports": sorted(imports - {path}),
        "external": sorted(external - {""}),
        "unresolved": sorted(unresolved),
        "references": sorted(references - {path}),
        "possible_files": sorted(index.candidates(values) - references - {path}),
    }


def dynamic_links(index: Modules, path: str, calls: list[ast.Call], values: set[str]) -> dict:
    dynamic, module_strings = [], set()
    for call in calls:
        name = call_name(call)
        if name in {
            "getfixturevalue",
            "import_module",
            "__import__",
            "exec_module",
            "run_path",
            "run_module",
            "spec_from_file_location",
            "exec",
            "eval",
            "importorskip",
        }:
            target = literal(call.args[0]) if call.args else ""
            dynamic.append(
                [
                    name,
                    call.lineno,
                    target
                    if name in {"getfixturevalue", "import_module", "__import__", "importorskip"}
                    else "",
                ]
            )
    # Include direct module literals, e.g. sys.executable -m beta_engine.experiment_gen2.internal.
    # This is deliberately separate from imports. A string does not prove execution.
    module_strings.update(index.names[v] for v in values if "." in v and v in index.names)
    return {"module_literals": sorted(module_strings - {path}), "dynamic": sorted(dynamic)}


def recovery_call(name: str) -> bool:
    return name.lstrip("_").startswith(
        (
            "migrate",
            "restore",
            "recover",
            "restart",
            "reopen",
            "preview_restore",
            "preview_current_branch_restore",
            "install_restored",
            "import_run_l2",
        )
    )


def python_facts(root: Path, path: str, index: Modules) -> dict:
    tree = ast.parse((root / path).read_bytes(), filename=path)
    nodes = list(ast.walk(tree))
    values = {literal(node) for node in nodes}
    calls = [node for node in nodes if isinstance(node, ast.Call)]
    facts = {**python_links(path, index, nodes, values), **dynamic_links(index, path, calls, values)}
    if path.startswith("src/"):
        return facts
    environment = sorted(
        v
        for v in values
        if re.fullmatch(r"(?:G2_|BETA_ENGINE_|SQUASH_|GLOBAL_SLOT_|SAVED_V2_|GITHUB_)[A-Z0-9_]+", v)
    )
    document = ast.get_docstring(tree) or ""
    call_names = {call_name(node) for node in calls}
    bindings = index.symbols(path, tree)
    if not path.startswith(("tests/", "tools/tests/")):
        # Standalone evidence verifiers need workflow artifacts before setUp can run.
        classes = {
            node.name
            for node in tree.body
            if isinstance(node, ast.ClassDef)
            and any(
                (getattr(base, "attr", None) or getattr(base, "id", None))
                in {"TestCase", "IsolatedAsyncioTestCase"}
                for base in node.bases
            )
        }
        if classes:
            facts["unittest_declarations"] = {
                name: decl
                for name, decl in contracts(tree, bindings).items()
                if name.partition(".")[0] in classes
            }
    test_calls = [
        {"line": call.lineno, "targets": possible_callees([call], bindings)}
        for call in calls
        if call_name(call).startswith("test_")
    ]
    signals = {
        "ApiServer",
        "TestClient",
        "create_app",
        "build_runtime",
        "create_engine",
        "connect",
        "fork",
        "backup",
        "save_tour",
        "sync_playwright",
        "async_playwright",
        "launch",
        "run",
        "Popen",
        "patch",
        "skip",
        "importorskip",
    }
    return {
        **facts,
        "description": document.strip().split("\n")[0][:220],
        "test_calls": test_calls,
        **anchors(nodes),
        "calls": sorted(name for name in call_names if name in signals or recovery_call(name)),
        "format_literals": sorted(
            values.intersection({"saved_v1", "saved_v2", "saved_v2.rope.1", "g2.ledger.l5.v1"})
        ),
        "environment": environment,
        "routes": sorted(
            v
            for v in values
            if len(v) < 160
            and re.match(
                r"^/(?:admin|run-containers|viewer|world|public|calendar-tour|saved-revisions|"
                r"restore(?:-preflight)?)(?:/|$)",
                v,
            )
        ),
        "contracts": contracts(tree, bindings) if path.startswith(("tests/", "tools/tests/")) else {},
    }


def web_facts(path: str, row: dict, index: Modules) -> dict:
    imports, mocks, external, missing = set(), set(), set(), set()
    for kind, name in row["edges"]:
        if not name.startswith("."):
            external.add(name)
        elif resolved := index.web(path, name):
            (mocks if kind == "mock" else imports).add(resolved)
        else:
            missing.add(name)
    references = {posixpath.normpath("web/" + name) for name in row["files"]}
    return {
        "imports": sorted(imports),
        "external": sorted(external),
        "unresolved": sorted(missing),
        "mock_targets": sorted(mocks),
        "mock_lines": row["mocks"],
        "dynamic": row["dynamic"],
        "references": sorted(references & index.tracked - {path}),
        "assertions": row["assertions"],
        "tests": row["tests"] if path.endswith(".test.mjs") else [],
    }


def dependencies(node: dict) -> set[str]:
    return set().union(
        *(
            node.get(k, [])
            for k in (
                "imports",
                "fixtures",
                "definitions",
                "setup",
                "module_literals",
                "references",
                "possible_files",
                "mock_targets",
                "possible_fixtures",
            )
        )
    )


def closure(graph: dict, start: str) -> set[str]:
    """Recover indirect references from the adjacency list, including import cycles."""
    seen, pending = {start}, [start]
    while pending:
        for path in dependencies(graph.get(pending.pop(), {})):
            if path not in seen:
                pending.append(path)
                seen.add(path)
    return seen - {start}
