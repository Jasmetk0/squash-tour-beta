"""Static dependency edges and review anchors. No test selection or source execution."""

from __future__ import annotations

import ast
import posixpath
import re
from collections import defaultdict
from hashlib import sha256
from importlib.util import resolve_name
from pathlib import Path, PurePosixPath

from .paths import read_regular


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
        resolved = self.child_modules(base, node.names)
        if base in self.names or len(resolved) != len(node.names):
            resolved.append(base)
        return resolved

    def child_modules(self, base: str, aliases: list[ast.alias]) -> list[str]:
        children = (base + "." + alias.name for alias in aliases)
        return [name for name in children if name in self.names]

    def imported_symbol(self, path: str, base: str, alias: ast.alias) -> str | None:
        if child := self.resolve(path, base + "." + alias.name):
            return child
        origin = self.resolve(path, base)
        return origin + "::" + alias.name if origin else None

    def bindings(self, path: str, node: ast.stmt):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node.name, path + "::" + node.name
            return
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            return
        base = self.base(path, node) if isinstance(node, ast.ImportFrom) else None
        for alias in node.names:
            origin = (
                self.imported_symbol(path, base, alias)
                if base is not None
                else self.resolve(path, alias.name)
            )
            yield alias.asname or alias.name, origin

    def symbols(self, path: str, tree: ast.Module) -> dict:
        """Simple top-level names only. Locals and monkeypatching may shadow them."""
        bindings = (pair for node in tree.body for pair in self.bindings(path, node))
        return {name: origin for name, origin in bindings if origin}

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


def raises_guard(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and call_name(node) in {"raises", "assertRaises", "assertRaisesRegex"}


def anchors(nodes: list[ast.AST]) -> dict:
    assertions = [node.lineno for node in nodes if isinstance(node, ast.Assert)]
    raises = [node.lineno for node in nodes if raises_guard(node)]
    return {"assertions": sorted(assertions), "raises": sorted(raises)}


def attribute_origin(module: str, member: str) -> str:
    """Distinguish a module member from a method on an imported class."""
    separator = "." if "::" in module else "::"
    return module + separator + member


def bound_name(function: ast.expr, bindings: dict) -> str | None:
    if isinstance(function, ast.Name):
        return bindings.get(function.id)
    if not isinstance(function, ast.Attribute) or not isinstance(function.value, ast.Name):
        return None
    module = bindings.get(function.value.id)
    return attribute_origin(module, function.attr) if module else None


def possible_callees(nodes: list[ast.AST], bindings: dict) -> list[str]:
    calls = (node.func for node in nodes if isinstance(node, ast.Call))
    return sorted({name for function in calls if (name := bound_name(function, bindings))})


def declared_tests(body: list[ast.stmt], prefix: str = ""):
    for node in body:
        if isinstance(node, ast.ClassDef):
            yield from declared_tests(node.body, prefix + node.name + ".")
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            yield prefix + node.name, node


def contracts(tree: ast.Module, bindings: dict) -> dict:
    """Body hashes are only comparison leads. Fixtures, bindings and inputs can differ."""
    declarations = {}
    for symbol, node in declared_tests(tree.body):
        syntax = ast.dump(ast.Module(body=node.body, type_ignores=[]))
        nodes = list(ast.walk(node))
        declarations[symbol] = {
            "line": node.lineno,
            "body_sha256": sha256(syntax.encode()).hexdigest(),
            "decorators": [d.lineno for d in node.decorator_list],
            "possible_callees": possible_callees(nodes, bindings),
            **anchors(nodes),
        }
    return declarations


def literal(node: ast.AST) -> str:
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ""


def joined_path(node: ast.BinOp) -> str:
    """Resolve the literal tail of ROOT / 'scripts' / 'driver.py' without eval."""
    parts = []
    while isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        part = literal(node.right)
        if not part:
            break
        parts.append(part)
        node = node.left
    return "/".join(reversed(parts))


def import_names(nodes: list[ast.AST], path: str, index: Modules):
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield from index.imports(path, node)


def import_links(path: str, index: Modules, nodes: list[ast.AST]) -> dict:
    imports, external, unresolved = set(), set(), set()
    for name in import_names(nodes, path, index):
        if resolved := index.resolve(path, name):
            imports.add(resolved)
        elif name.startswith(("beta_engine.", "tools.", "tests.", "test_", "scripts.")):
            unresolved.add(name)
        else:
            external.add(name.partition(".")[0])
    return {
        "imports": sorted(imports - {path}),
        "external": sorted(external - {""}),
        "unresolved": sorted(unresolved),
    }


def tracked_references(nodes: list[ast.AST], tracked: set[str]) -> set[str]:
    references = set()
    for node in nodes:
        value = joined_path(node) if isinstance(node, ast.BinOp) else literal(node)
        if value and value in tracked:
            references.add(value)
    return references


def python_links(path: str, index: Modules, nodes: list[ast.AST], values: set[str]) -> dict:
    references = tracked_references(nodes, index.tracked)
    return {
        **import_links(path, index, nodes),
        "references": sorted(references - {path}),
        "possible_files": sorted(index.candidates(values) - references - {path}),
    }


LITERAL_TARGETS = {"getfixturevalue", "import_module", "__import__", "importorskip"}
DYNAMIC_CALLS = LITERAL_TARGETS | {
    "exec_module",
    "run_path",
    "run_module",
    "spec_from_file_location",
    "exec",
    "eval",
}


def dynamic_calls(calls: list[ast.Call]):
    for call in calls:
        name = call_name(call)
        if name in DYNAMIC_CALLS:
            target = literal(call.args[0]) if name in LITERAL_TARGETS and call.args else ""
            yield [name, call.lineno, target]


def dynamic_links(index: Modules, path: str, calls: list[ast.Call], values: set[str]) -> dict:
    # Include direct module literals, e.g. sys.executable -m beta_engine.experiment_gen2.internal.
    # This is deliberately separate from imports. A string does not prove execution.
    module_strings = {index.names[v] for v in values if "." in v and v in index.names}
    return {
        "module_literals": sorted(module_strings - {path}),
        "dynamic": sorted(dynamic_calls(calls)),
    }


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


TEST_DIRECTORIES = ("tests/", "tools/tests/")
ENVIRONMENT = re.compile(r"(?:G2_|BETA_ENGINE_|SQUASH_|GLOBAL_SLOT_|SAVED_V2_|GITHUB_)[A-Z0-9_]+")
ROUTE = re.compile(
    r"^/(?:admin|run-containers|viewer|world|public|calendar-tour|saved-revisions|"
    r"restore(?:-preflight)?)(?:/|$)"
)
STORAGE_FORMATS = {"saved_v1", "saved_v2", "saved_v2.rope.1", "g2.ledger.l5.v1"}
SIGNALS = {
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


def unittest_class(node: ast.stmt) -> bool:
    if not isinstance(node, ast.ClassDef):
        return False
    names = (getattr(base, "attr", None) or getattr(base, "id", None) for base in node.bases)
    return any(name in {"TestCase", "IsolatedAsyncioTestCase"} for name in names)


def standalone_tests(tree: ast.Module, bindings: dict, classes: set[str]) -> dict:
    return {
        name: decl for name, decl in contracts(tree, bindings).items() if name.partition(".")[0] in classes
    }


def contract_evidence(tree: ast.Module, bindings: dict, path: str) -> dict:
    if path.startswith(TEST_DIRECTORIES):
        return {"contracts": contracts(tree, bindings)}
    # Standalone evidence verifiers need workflow artifacts before setUp can run.
    classes = {node.name for node in tree.body if unittest_class(node)}
    facts = {"contracts": {}}
    if classes:
        facts["unittest_declarations"] = standalone_tests(tree, bindings, classes)
    return facts


def route_literals(values: set[str]) -> list[str]:
    return sorted(v for v in values if len(v) < 160 and ROUTE.match(v))


def literal_evidence(values: set[str]) -> dict:
    return {
        "format_literals": sorted(values.intersection(STORAGE_FORMATS)),
        "environment": sorted(v for v in values if ENVIRONMENT.fullmatch(v)),
        "routes": route_literals(values),
    }


def runtime_signals(calls: list[ast.Call]) -> list[str]:
    names = {call_name(node) for node in calls}
    return sorted(name for name in names if name in SIGNALS or recovery_call(name))


def call_evidence(calls: list[ast.Call], bindings: dict) -> dict:
    return {
        "calls": runtime_signals(calls),
        "test_calls": [
            {"line": call.lineno, "targets": possible_callees([call], bindings)}
            for call in calls
            if call_name(call).startswith("test_")
        ],
    }


def python_facts(root: Path, path: str, index: Modules) -> dict:
    tree = ast.parse(read_regular(root, Path(path)), filename=path)
    nodes = list(ast.walk(tree))
    values = {literal(node) for node in nodes}
    calls = [node for node in nodes if isinstance(node, ast.Call)]
    facts = {
        **python_links(path, index, nodes, values),
        **dynamic_links(index, path, calls, values),
    }
    if path.startswith("src/"):
        return facts
    bindings = index.symbols(path, tree)
    document = ast.get_docstring(tree) or ""
    return {
        **facts,
        "description": document.strip().split("\n")[0][:220],
        **anchors(nodes),
        **contract_evidence(tree, bindings, path),
        **literal_evidence(values),
        **call_evidence(calls, bindings),
    }


def web_edges(path: str, edges: list, index: Modules) -> dict:
    imports, mocks, external, missing = set(), set(), set(), set()
    for kind, name in edges:
        if not name.startswith("."):
            external.add(name)
            continue
        resolved = index.web(path, name)
        if not resolved:
            missing.add(name)
            continue
        targets = mocks if kind == "mock" else imports
        targets.add(resolved)
    return {
        "imports": sorted(imports),
        "external": sorted(external),
        "unresolved": sorted(missing),
        "mock_targets": sorted(mocks),
    }


def web_facts(path: str, row: dict, index: Modules) -> dict:
    references = {posixpath.normpath("web/" + name) for name in row["files"]}
    return {
        **web_edges(path, row["edges"], index),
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
