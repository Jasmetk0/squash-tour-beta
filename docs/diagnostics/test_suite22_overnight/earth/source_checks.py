"""Replay the source transformations and reject early release of a live response."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from compare import restored_module_sha

from scripts.profile_native_week_ab import git, require


def rejected(original, candidate, case):
    try:
        restored_module_sha(original, candidate)
    except ValueError as exc:
        require(
            case["rejection"] in str(exc),
            f"Unexpected rejection for {case['variation']}",
        )
    else:
        raise ValueError(f"{case['variation']} bypassed comparison")


def review(directory):
    controls = json.loads(
        (directory / "module-controls.json").read_text(encoding="utf-8")
    )
    before = git("show", f"{controls['baseline']}:{controls['module']}")
    after = git("show", f"{controls['candidate']}:{controls['module']}")
    require(
        restored_module_sha(before, after) == controls["restored_module_ast_sha256"],
        "Unexpected normalized module",
    )
    for case in controls["in_memory_only"]:
        require(after.count(case["pattern"]) == case["changed"], "Unexpected pattern")
        rejected(before, after.replace(case["pattern"], case["replace"]), case)
    assertion, release = (
        "assert replay_pool == pool_preview",
        "del replay_pool, pool_preview",
    )
    changed = after.replace(
        f"{assertion}\n        {release}", f"{release}\n        {assertion}"
    )
    rejected(
        before, changed, {"variation": "early release", "rejection": "still in use"}
    )
    print("Source controls passed, including early release")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    review(parser.parse_args().directory)
