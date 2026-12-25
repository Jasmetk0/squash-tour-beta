"""How much Gen I code does Gen II still need, in one real week and by static imports?"""

import ast
import sys
import tempfile
from collections import Counter
from pathlib import Path
from unittest import mock

from common import new_career, opened, week_request

SRC = Path.cwd() / "src"
STOCK_APP = {"beta_engine.main", "beta_engine.api.routes", "beta_engine.api.deps"}


def lines(path):
    return sum(1 for _ in Path(path).open(encoding="utf-8"))


def layer(module):
    return "gen2" if "gen2" in module else (module.split(".") + ["root"])[1]


def play_week():
    """Execute and save one week; return every production name replaced on the way."""
    import beta_engine.api.gen2_managed_admin  # noqa: F401 - the web entry point belongs to the week

    replaced, original = set(), mock.patch.object

    def spy(target, attribute, *args, **kwargs):
        replaced.add((getattr(target, "__name__", str(target)), attribute))
        return original(target, attribute, *args, **kwargs)

    with tempfile.TemporaryDirectory() as folder, opened(new_career(folder, population=60)) as (_, runtime):
        mock.patch.object = spy
        try:
            runtime.execute(week_request(runtime, "week"))
            runtime.save("save")
        finally:
            mock.patch.object = original
    return replaced


def imports(module, path, modules):
    package = module if path.name == "__init__.py" else module.rpartition(".")[0]
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                parents = package.split(".")
                base = ".".join(parents[: len(parents) - node.level + 1] + ([base] if base else []))
            found |= {base} | {f"{base}.{alias.name}" for alias in node.names}
    return found & modules.keys()


def closure():
    modules = {}
    for path in SRC.rglob("*.py"):
        name = ".".join(path.relative_to(SRC).with_suffix("").parts)
        modules[name.removesuffix(".__init__")] = path
    waiting = [name for name in modules if name.startswith("beta_engine.api.gen2")]
    waiting += ["beta_engine.experiment_gen2.internal", "beta_engine.experiment_gen2.runtime_l5"]
    needed = set()
    while waiting:
        name = waiting.pop()
        if name in needed or name in STOCK_APP:
            continue
        needed.add(name)
        parts = name.split(".")
        parents = {".".join(parts[:depth]) for depth in range(1, len(parts))} & modules.keys()
        waiting += (imports(name, modules[name], modules) | parents) - needed
    return modules, needed


def table(names, path_of):
    total = Counter()
    for name in names:
        total[layer(name)] += lines(path_of(name))
    return f"{len(names)} modules, {sum(total.values())} lines {dict(total.most_common())}"


def main():
    replaced = play_week()
    loaded = {name for name, module in sys.modules.items() if name.startswith("beta_engine") and getattr(module, "__file__", None)}
    print("loaded by one Gen II week:", table(loaded, lambda name: sys.modules[name].__file__))
    print("production names replaced during that week:", len(replaced))
    modules, needed = closure()
    print("static closure of Gen II:", table(needed, modules.get))
    print("not reachable from Gen II:", table(modules.keys() - needed, modules.get))


if __name__ == "__main__":
    main()
