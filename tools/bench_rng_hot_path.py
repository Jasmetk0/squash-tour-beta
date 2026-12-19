"""Deterministic micro-benchmark for ``DeterministicRng.derive`` and ``branch``.

Runs 250,000 ``derive()`` calls (mix of 0, 1, 2, 3, and 4 parts modeled after
MatchEngine call patterns) plus 50,000 ``branch()`` calls across warm and fresh
RNG instances, using no ambient randomness (no ``random`` module). Reports wall
times, throughput, and the exact SHA-256 digest of all derived 128-bit seeds.

Usage:
    PYTHONHASHSEED=0 PYTHONPATH=src:. python3 tools/bench_rng_hot_path.py
    PYTHONHASHSEED=0 PYTHONPATH=src:. python3 tools/bench_rng_hot_path.py --repeats 3
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

DERIVE_ROUNDS = 12_500  # 20 calls per round = 250,000 derive() calls
BRANCH_ROUNDS = 10_000  # 5 calls per round = 50,000 branch() calls


def _seed_from_tag(tag: str) -> int:
    digest = hashlib.sha256(tag.encode("utf-8")).digest()
    return int.from_bytes(digest[:16], "big")


def _run_derive_round(rng, step: int, hasher, seed_scope) -> None:
    """Execute 20 derive calls: 2x 0-part, 10x 1-part, 6x 2-part, 1x 3-part, 1x 4-part."""
    match_scope = seed_scope.MATCH
    derive = rng.derive
    update = hasher.update

    # 0 parts (2 calls)
    update(derive(seed_scope.SEASON).value.to_bytes(16, "big"))
    update(derive(seed_scope.WEEK).value.to_bytes(16, "big"))
    # 1 part (10 calls)
    for label in (
        "opening",
        "control",
        "closure",
        "duration",
        "hidden-control",
        "rule-situation-v1",
        "timeline-v1",
        "initial-server",
        "server-intent",
        "receiver-intent",
    ):
        update(derive(match_scope, label).value.to_bytes(16, "big"))
    # 2 parts (6 calls)
    set_num = (step % 5) + 1
    rally = (step % 60) + 1
    update(derive(match_scope, "set", set_num).value.to_bytes(16, "big"))
    update(derive(match_scope, "rally-effort", rally).value.to_bytes(16, "big"))
    update(derive(match_scope, "rally-detail", rally).value.to_bytes(16, "big"))
    update(derive(match_scope, "segment", step % 8).value.to_bytes(16, "big"))
    update(derive(match_scope, "between-rally", rally).value.to_bytes(16, "big"))
    update(derive(match_scope, "terminal", "cause").value.to_bytes(16, "big"))
    # 3+ parts (2 calls)
    update(derive(match_scope, "match-id", "player-a", "player-b").value.to_bytes(16, "big"))
    update(derive(match_scope, "rally", set_num, rally, "ext").value.to_bytes(16, "big"))


def _run_branch_round(rng, step: int, hasher, seed_scope) -> None:
    """Execute 5 branch calls spanning 0..3 parts and child derivation."""
    match_scope = seed_scope.MATCH
    update = hasher.update

    update(rng.branch(seed_scope.GLOBAL).seed.value.to_bytes(16, "big"))
    child = rng.branch(match_scope, "set", (step % 5) + 1)
    update(child.seed.value.to_bytes(16, "big"))
    update(child.branch(match_scope, "rally-effort", step % 60).seed.value.to_bytes(16, "big"))
    update(child.branch(match_scope, "hidden-control").seed.value.to_bytes(16, "big"))
    update(rng.branch(match_scope, "m", "a", "b").seed.value.to_bytes(16, "big"))


def _benchmark_once() -> dict[str, object]:
    from beta_engine.core import DeterministicRng
    from beta_engine.core.types import SeedScope

    derive_hasher = hashlib.sha256()
    derive_rngs = (
        DeterministicRng(_seed_from_tag("rng-bench-root-0")),
        DeterministicRng(_seed_from_tag("rng-bench-root-1")),
    )
    t0 = time.perf_counter()
    for step in range(DERIVE_ROUNDS):
        _run_derive_round(derive_rngs[step & 1], step, derive_hasher, SeedScope)
    derive_s = time.perf_counter() - t0

    branch_hasher = hashlib.sha256()
    branch_rngs = (
        DeterministicRng(_seed_from_tag("rng-bench-branch-0")),
        DeterministicRng(_seed_from_tag("rng-bench-branch-1")),
    )
    t1 = time.perf_counter()
    for step in range(BRANCH_ROUNDS):
        _run_branch_round(branch_rngs[step & 1], step, branch_hasher, SeedScope)
    branch_s = time.perf_counter() - t1

    combined = hashlib.sha256(derive_hasher.digest() + branch_hasher.digest()).hexdigest()
    derive_calls = DERIVE_ROUNDS * 20
    branch_calls = BRANCH_ROUNDS * 5
    return {
        "derive_calls": derive_calls,
        "branch_calls": branch_calls,
        "derive_seconds": round(derive_s, 6),
        "branch_seconds": round(branch_s, 6),
        "total_seconds": round(derive_s + branch_s, 6),
        "derive_per_sec": round(derive_calls / derive_s, 1),
        "branch_per_sec": round(branch_calls / branch_s, 1),
        "derive_sha256": derive_hasher.hexdigest(),
        "branch_sha256": branch_hasher.hexdigest(),
        "sha256": combined,
    }


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    mid = len(ordered) // 2
    return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2.0


def _parse_args(argv: list[str] | None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args(argv)
    if args.repeats < 1:
        raise ValueError("--repeats must be >= 1")
    return args.repeats


def _verify_repeats(runs: list[dict[str, object]]) -> None:
    digests = {str(run["sha256"]) for run in runs}
    if len(digests) != 1:
        raise RuntimeError(f"Non-deterministic SHA-256 across repeats: {sorted(digests)}")


def _median_field(runs: list[dict[str, object]], key: str, digits: int) -> float:
    return round(_median([float(r[key]) for r in runs]), digits)


def _build_summary(runs: list[dict[str, object]]) -> dict[str, object]:
    first = runs[0]
    return {
        "repeats": len(runs),
        "derive_calls": first["derive_calls"],
        "branch_calls": first["branch_calls"],
        "median_derive_seconds": _median_field(runs, "derive_seconds", 6),
        "median_branch_seconds": _median_field(runs, "branch_seconds", 6),
        "median_total_seconds": _median_field(runs, "total_seconds", 6),
        "median_derive_per_sec": _median_field(runs, "derive_per_sec", 1),
        "median_branch_per_sec": _median_field(runs, "branch_per_sec", 1),
        "derive_sha256": first["derive_sha256"],
        "branch_sha256": first["branch_sha256"],
        "sha256": first["sha256"],
        "runs": runs,
    }


def main(argv: list[str] | None = None) -> int:
    repeats = _parse_args(argv)
    runs = [_benchmark_once() for _ in range(repeats)]
    _verify_repeats(runs)
    print(json.dumps(_build_summary(runs), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
