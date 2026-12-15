"""Conservative joins to optional, previously verified Fast CI timings."""

from __future__ import annotations

import json
import math
import re
import subprocess
from hashlib import sha256
from pathlib import Path

from .paths import read_json


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True, encoding="utf-8").strip()


def valid_time(value) -> bool:
    if type(value) not in (float, int):
        return False
    return math.isfinite(value) and value >= 0


def valid_run_id(value) -> bool:
    return type(value) is int and value > 0


def observed_tree(root: Path, checkout: str) -> str:
    if git(root, "cat-file", "-t", checkout) != "commit":
        raise ValueError("Observed checkout must identify a commit")
    return git(root, "rev-parse", "--verify", checkout + "^{tree}")


def observation_source(root: Path, raw: dict) -> dict:
    checkout = raw["checkout"]
    if not re.fullmatch(r"[a-f0-9]{40}", checkout) or not valid_run_id(raw["run_id"]):
        raise ValueError("Invalid run identity")
    tree = observed_tree(root, checkout)
    if tree != git(root, "rev-parse", "HEAD^{tree}") or tree != raw.get("tree", tree):
        raise ValueError("Observed checkout tree mismatch")
    return {"run_id": raw["run_id"], "checkout": checkout, "tree": tree}


def measured_seconds(module: str, row: dict, nodeids: list[str]) -> float:
    if row["nodeids"] != nodeids or not valid_time(row["phase_seconds"]):
        raise ValueError(f"Different nodes or invalid timing for {module}")
    return row["phase_seconds"]


def observations(root: Path, raw: dict, critical: dict) -> tuple[dict, dict]:
    """Accept historical costs only for identical trees and complete ordered IDs."""
    source = observation_source(root, raw)
    values = raw["modules"]
    if not critical or set(values) != set(critical):
        raise ValueError("Incomplete or unexpected timing modules")
    seconds = {path: measured_seconds(path, values[path], nodes) for path, nodes in critical.items()}
    return source, seconds


def valid_estimate_row(version: int, row) -> bool:
    if version not in (1, 2) or not isinstance(row, list):
        return False
    return len(row) == version + 1


def node_digest(nodes: list[str]) -> str:
    wire = json.dumps(nodes, ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return sha256(wire).hexdigest()


def matching_estimate(row: list, version: int, nodes: list[str]) -> bool:
    count = row[0]
    if type(count) is not int or count != len(nodes):
        return False
    if not valid_time(row[1]):
        return False
    return version != 2 or row[2] == node_digest(nodes)


def estimate_for(weights: dict, path: str, nodes: list[str]) -> tuple:
    row = weights["measurements"].get(path)
    if row is None:
        return None, None
    version = weights.get("schema_version", 1)
    if not valid_estimate_row(version, row):
        raise ValueError(f"Unknown estimate format for {path}")
    return row[0], row[1] if matching_estimate(row, version, nodes) else None


def attach_durations(root: Path, modules: dict, critical: dict, timings: dict | None) -> dict:
    weights = read_json(root, Path("tools/fast_ci_observed_module_seconds.json"))
    metadata = {k: v for k, v in weights.items() if k != "measurements"}
    provenance, observed = observations(root, timings, critical) if timings is not None else (None, {})
    for path, nodes in critical.items():
        count, estimate = estimate_for(weights, path, nodes)
        modules[path]["critical_seconds"] = {
            "observed_phases": observed.get(path),
            "estimated_phases": estimate,
            "estimate_case_count": count,
        }
    return {"observation": provenance, "estimates": metadata}
