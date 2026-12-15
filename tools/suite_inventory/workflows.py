"""Read workflow declarations. A path filter never implies a test execution."""

from __future__ import annotations

import re
from collections import defaultdict
from functools import lru_cache

import yaml


class WorkflowLoader(yaml.BaseLoader):
    # BaseLoader retains 'on', version strings, expressions and matrix keys.
    def construct_mapping(self, node, deep=False):
        result = super().construct_mapping(node, deep)
        if len(result) != len(node.value):
            raise ValueError(f"Duplicate YAML key at {node.start_mark}")
        return result


@lru_cache(maxsize=2048)
def path_pattern(pattern: str) -> re.Pattern | None:
    """Only for a descriptive reverse index of simple positive PR watches."""
    if not re.fullmatch(r"[a-zA-Z0-9._/*-]+", pattern):
        return None
    wildcards = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*"}
    parts = re.split(r"(\*\*/|\*\*|\*)", pattern)
    return re.compile("".join(wildcards.get(p, re.escape(p)) for p in parts))


def indexed_paths(glob: str, regex: re.Pattern, paths: set[str]):
    candidates = paths if "*" in glob else paths.intersection({glob})
    return ((path, glob) for path in candidates if regex.fullmatch(path))


def matching_paths(spec: dict, paths: set[str]):
    pr = spec["on"].get("pull_request") or {}
    for glob in pr.get("paths", []):
        regex = path_pattern(glob)
        if not regex:
            spec.setdefault("unindexed_paths", []).append(glob)
            continue
        yield from indexed_paths(glob, regex, paths)


def watches(workflows: dict, paths: set[str]) -> dict:
    by_path = defaultdict(dict)
    for workflow, spec in workflows.items():
        for path, glob in matching_paths(spec, paths):
            by_path[path].setdefault(workflow, []).append(glob)
    return by_path


PATH = re.compile(
    r"(?<![\w/])(?:harness/|\.\./)?((?:tools|tests|scripts|web|src)/[\w./-]+?\.(?:py|tsx?|mjs))\b"
)
MODULE = re.compile(r"-m\s+((?:tools|scripts)\.[.\w]+)")
PY = re.compile(r"(?:\bpython3?|\$\w*[Pp]ython\"?)\s+(?:-[Iu]\s+)?")
STEP_KEYS = ("name", "uses", "if", "working-directory", "shell", "id")
JOB_KEYS = ("name", "if", "strategy", "runs-on", "uses", "timeout-minutes", "needs", "defaults")
WITH_KEYS = ("ref", "repository", "path", "python-version", "node-version", "cache", "cache-dependency-path")


def visible_environment(environment: dict) -> dict:
    return {
        k: v
        for k, v in environment.items()
        if not re.search("TOKEN|SECRET|PASSWORD|KEY", k) and "secrets." not in v
    }


def subset(source: dict, keys: tuple[str, ...]) -> dict:
    result = {k: source[k] for k in keys if k in source}
    if "env" in source:
        result["env"] = visible_environment(source["env"])
    return result


def project_path(path: str) -> str:
    if path.startswith("src/") and path.endswith((".ts", ".tsx")):
        return "web/" + path
    return path


def target_paths(command: str, matrix: dict) -> set[str]:
    paths = {m.replace(".", "/") + ".py" for m in MODULE.findall(command)}
    paths.update(project_path(path) for path in PATH.findall(command))
    if "scripts/${SCRIPT}_browser_acceptance.py" in command:
        paths.update(f"scripts/{s}_browser_acceptance.py" for s in matrix.get("script", []))
    return paths


COMMAND_PATTERNS = (
    ("embedded pytest", re.compile(r"pytest\.main\(")),
    (
        "embedded pytest",
        re.compile(r"""sys\.executable,\s*['"]-m['"],\s*['"]pytest['"]"""),
    ),
    ("pytest", re.compile(r"^pytest\b")),
    ("pytest", re.compile(r"\bpython3?\s+-m\s+pytest\b")),
    ("vitest", re.compile(r"\bnpm (?:--prefix web )?(?:run )?test\b")),
    ("web build", re.compile(r"\bnpm (?:--prefix web )?run build\b")),
    ("node:test", re.compile(r"node --test")),
    ("compile", re.compile(r"py_compile|compileall")),
    ("driver", MODULE),
)


def direct_driver(line: str) -> bool:
    if "scripts/${SCRIPT}_browser_acceptance.py" in line:
        return True
    interpreter = PY.search(line) or "node " in line
    return bool(interpreter and PATH.search(line))


def kind(line: str) -> str | None:
    for label, pattern in COMMAND_PATTERNS:
        if pattern.search(line):
            return label
    return "driver" if direct_driver(line) else None


def command_lines(run: str):
    for number, line in enumerate(run.replace("\\\n", " ").splitlines(), 1):
        text = line.strip()
        if text and not text.startswith("#"):
            yield number, text


def target_scope(paths: set[str], tracked: set[str]) -> dict:
    return {"paths": sorted(paths & tracked), "outside_tree": sorted(paths - tracked)}


def collection_hint(line: str, paths: set[str]) -> bool:
    if "--collect-only" in line:
        return True
    return "tools/run_pr_critical_shard.py" in paths and "--audit" in line


def commands(run: str, matrix: dict, tracked: set[str]) -> list[dict]:
    """Inventory literal command sites, leave control flow and shell expansion visible."""
    results = []
    remaining = set()
    for number, line in command_lines(run):
        paths = target_paths(line, matrix)
        category = kind(line)
        if not category:
            remaining.update(paths)
            continue
        results.append(
            {
                "kind": category,
                "line": line,
                "logical_line": number,
                "collect_only_hint": collection_hint(line, paths),
                **target_scope(paths, tracked),
            }
        )
    if remaining:
        # Inline Python, argv assembled by a loop, or a probed path. Keep these out
        # of direct execution counts even if the same job has other literal commands.
        results.append({"kind": "reference", **target_scope(remaining, tracked)})
    return results


def guard_hints(run: str) -> list[str]:
    hints = []
    for line in run.splitlines():
        content = line.lstrip()
        if re.search(r"TOKEN|PASSWORD|SECRET|secrets\.", content):
            continue
        if content.startswith(("case ", "if ", "elif ")) or re.fullmatch(r"[\w|*-]+\)\s*", content):
            hints.append(content.rstrip())
    return hints


def installation(run: str) -> list[str]:
    return [
        line.strip()
        for line in run.splitlines()
        if re.search(r"pip install|npm (?:--prefix web )?ci|requirements/.*\.txt", line)
        and not line.lstrip().startswith("#")
    ]


def describe_step(number: int, step: dict, matrix: dict, tracked: set[str]) -> dict:
    row = {**subset(step, STEP_KEYS), "step": number}
    options = step.get("with", {})
    if "filters" in options:
        row["area_filters"] = yaml.load(options["filters"], Loader=WorkflowLoader)
    if keep := subset(options, WITH_KEYS):
        row["with"] = keep
    run = step.get("run", "")
    if sites := commands(run, matrix, tracked):
        row["commands"] = sites
        if guards := guard_hints(run):
            row["guard_hints"] = guards
    if setup := installation(run):
        row["installation"] = setup
    return row


def describe_workflow(source: str, tracked: set[str]) -> dict:
    workflow = yaml.load(source, Loader=WorkflowLoader)
    record = subset(workflow, ("name", "on", "concurrency"))
    record["jobs"] = {}
    for key, job in workflow["jobs"].items():
        matrix = job.get("strategy", {}).get("matrix", {})
        steps = [
            describe_step(number, step, matrix, tracked)
            for number, step in enumerate(job.get("steps", []), 1)
        ]
        record["jobs"][key] = {**subset(job, JOB_KEYS), "steps": steps}
    return record


def job_commands(info: dict):
    for step in info["steps"]:
        for command in step.get("commands", []):
            yield step["step"], command


def workflow_commands(workflows: dict):
    for workflow, spec in workflows.items():
        for job, info in spec["jobs"].items():
            for step, command in job_commands(info):
                yield {"workflow": workflow, "job": job, "step": step}, command


def command_index(workflows: dict) -> dict:
    by_path = defaultdict(list)
    for location, command in workflow_commands(workflows):
        for path in command["paths"]:
            by_path[path].append({**location, "kind": command["kind"]})
    return by_path
