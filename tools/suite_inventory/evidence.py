"""Conservative joins to optional, previously verified Fast CI timings."""

from __future__ import annotations

import json
import math
import re
import subprocess
from hashlib import sha256
from pathlib import Path


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True, encoding="utf-8").strip()


def unique_object(pairs: list) -> dict:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate evidence key")
    return obj


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def valid_time(value) -> bool:
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def observations(root: Path, path: Path, critical: dict) -> tuple[dict, dict]:
    """Accept historical costs only for identical trees and complete ordered IDs."""
    raw = read_json(path)
    checkout = raw["checkout"]
    if not re.fullmatch(r"[a-f0-9]{40}", checkout) or type(raw["run_id"]) is not int or raw["run_id"] <= 0:
        raise ValueError("Invalid run identity")
    if git(root, "cat-file", "-t", checkout) != "commit":
        raise ValueError("Observed checkout must identify a commit")
    tree = git(root, "rev-parse", "--verify", checkout + "^{tree}")
    if tree != git(root, "rev-parse", "HEAD^{tree}") or tree != raw.get("tree", tree):
        raise ValueError("Observed checkout tree mismatch")
    values = raw["modules"]
    if not critical or set(values) != set(critical):
        raise ValueError("Incomplete or unexpected timing modules")
    seconds = {}
    for module, nodeids in critical.items():
        row = values[module]
        if row["nodeids"] != nodeids or not valid_time(row["phase_seconds"]):
            raise ValueError(f"Different nodes or invalid timing for {module}")
        seconds[module] = row["phase_seconds"]
    return {"run_id": raw["run_id"], "checkout": checkout, "tree": tree}, seconds


def estimate_for(weights: dict, path: str, nodes: list[str]) -> tuple:
    row = weights["measurements"].get(path)
    if row is None:
        return None, None
    version = weights.get("schema_version", 1)
    if version not in (1, 2) or not isinstance(row, list) or len(row) != version + 1:
        raise ValueError(f"Unknown estimate format for {path}")
    count, value = row[:2]
    if type(count) is not int or count != len(nodes) or not valid_time(value):
        return count, None
    if version == 2:
        wire = json.dumps(nodes, ensure_ascii=True, separators=(",", ":")).encode("ascii")
        if row[2] != sha256(wire).hexdigest():
            return count, None
    return count, value


def attach_durations(root: Path, modules: dict, critical: dict, timing_file: Path | None) -> dict:
    weights = read_json(root / "tools/fast_ci_observed_module_seconds.json")
    metadata = {k: v for k, v in weights.items() if k != "measurements"}
    provenance, observed = observations(root, timing_file, critical) if timing_file else (None, {})
    for path, nodes in critical.items():
        count, estimate = estimate_for(weights, path, nodes)
        modules[path]["critical_seconds"] = {
            "observed_phases": observed.get(path),
            "estimated_phases": estimate,
            "estimate_case_count": count,
        }
    return {"observation": provenance, "estimates": metadata}
