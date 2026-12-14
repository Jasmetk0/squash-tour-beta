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


def watches(workflows: dict, paths: set[str]) -> dict:
    by_path = defaultdict(dict)
    for workflow, spec in workflows.items():
        pr = spec["on"].get("pull_request") or {}
        for glob in pr.get("paths", []):
            regex = path_pattern(glob)
            if not regex:
                spec.setdefault("unindexed_paths", []).append(glob)
                continue
            matches = [p for p in paths if regex.fullmatch(p)] if "*" in glob else [glob]
            for path in matches:
                if path in paths:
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


def subset(source: dict, keys: tuple[str, ...]) -> dict:
    result = {k: source[k] for k in keys if k in source}
    if "env" in source:
        result["env"] = {
            k: v
            for k, v in source["env"].items()
            if not re.search("TOKEN|SECRET|PASSWORD|KEY", k) and "secrets." not in v
        }
    return result


def target_paths(command: str, matrix: dict) -> set[str]:
    paths = {m.replace(".", "/") + ".py" for m in MODULE.findall(command)}
    paths.update(
        "web/" + p if p.startswith("src/") and p.endswith((".ts", ".tsx")) else p
        for p in PATH.findall(command)
    )
    if "scripts/${SCRIPT}_browser_acceptance.py" in command:
        paths.update(f"scripts/{s}_browser_acceptance.py" for s in matrix.get("script", []))
    return paths


def kind(line: str) -> str | None:
    if "pytest.main(" in line or re.search(r"""sys\.executable,\s*['"]-m['"],\s*['"]pytest['"]""", line):
        return "embedded pytest"
    if re.search(r"^pytest\b|\bpython3?\s+-m\s+pytest\b", line):
        return "pytest"
    if re.search(r"\bnpm (?:--prefix web )?(?:run )?test\b", line):
        return "vitest"
    if re.search(r"\bnpm (?:--prefix web )?run build\b", line):
        return "web build"
    if "node --test" in line:
        return "node:test"
    if "py_compile" in line or "compileall" in line:
        return "compile"
    if MODULE.search(line) or (PY.search(line) or "node " in line) and PATH.search(line):
        return "driver"
    if "scripts/${SCRIPT}_browser_acceptance.py" in line:
        return "driver"
    return None


def commands(run: str, matrix: dict, tracked: set[str]) -> list[dict]:
    """Inventory literal command sites, leave control flow and shell expansion visible."""
    results = []
    remaining = set()
    for number, line in enumerate(run.replace("\\\n", " ").splitlines(), 1):
        if not (line := line.strip()) or line.startswith("#"):
            continue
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
                "collect_only_hint": "--collect-only" in line
                or ("tools/run_pr_critical_shard.py" in paths and "--audit" in line),
                "paths": sorted(paths & tracked),
                "outside_tree": sorted(paths - tracked),
            }
        )
    if remaining:
        # Inline Python, argv assembled by a loop, or a probed path. Keep these out
        # of direct execution counts even if the same job has other literal commands.
        results.append(
            {
                "kind": "reference",
                "paths": sorted(remaining & tracked),
                "outside_tree": sorted(remaining - tracked),
            }
        )
    return results


def describe_workflow(source: str, tracked: set[str]) -> dict:
    workflow = yaml.load(source, Loader=WorkflowLoader)
    record = subset(workflow, ("name", "on", "concurrency"))
    record["jobs"] = {}
    for key, job in workflow["jobs"].items():
        matrix = job.get("strategy", {}).get("matrix", {})
        info = subset(job, JOB_KEYS)
        info["steps"] = []
        record["jobs"][key] = info
        for number, step in enumerate(job.get("steps", []), 1):
            row = subset(step, STEP_KEYS)
            row["step"] = number
            options = step.get("with", {})
            if "filters" in options:
                row["area_filters"] = yaml.load(options["filters"], Loader=WorkflowLoader)
            if keep := subset(options, WITH_KEYS):
                row["with"] = keep
            if sites := commands(step.get("run", ""), matrix, tracked):
                row["commands"] = sites
                guards = [
                    line.strip()
                    for line in step["run"].splitlines()
                    if re.match(r"^\s*(?:case |if |elif |[\w|*-]+\)\s*$)", line)
                    and not re.search(r"TOKEN|PASSWORD|SECRET|secrets\.", line)
                ]
                if guards:
                    row["guard_hints"] = guards
            if setup := [
                line.strip()
                for line in step.get("run", "").splitlines()
                if re.search(r"pip install|npm (?:--prefix web )?ci|requirements/.*\.txt", line)
                and not line.strip().startswith("#")
            ]:
                row["installation"] = setup
            info["steps"].append(row)
    return record


def command_index(workflows: dict) -> dict:
    by_path = defaultdict(list)
    for workflow, spec in workflows.items():
        for job, info in spec["jobs"].items():
            for step in info["steps"]:
                for command in step.get("commands", []):
                    for path in command["paths"]:
                        by_path[path].append(
                            {
                                "workflow": workflow,
                                "job": job,
                                "step": step["step"],
                                "kind": command["kind"],
                            }
                        )
    return by_path
