"""Profile the exact native Week Transition change-summary expression.

Actual production kernel and validated sporting DTOs, synthetic population.
No candidate yet; establish its distribution and cost before changing it.
Run in the unmodified common-baseline checkout.
"""
import ast
import inspect
import json
from pathlib import Path
import statistics
import time
from types import SimpleNamespace

from beta_engine.domain.players import calendar_sporting_week as sporting
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments import calendar_native_tour_week as native
from beta_engine.infrastructure.db.cyclic_gc import paused_cyclic_gc

from experiment_03_sporting_age import fixture, digest


def exact_summary():
    # Extract the actual assignment from the production function, not a
    # hand-transcribed approximation. Only the local sport input is needed.
    tree = ast.parse(inspect.getsource(native.prepare_native_tour_week))
    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "changes"
    ]
    assert len(matches) == 1
    wrapper = ast.parse("def summary(sport):\n    changes = None\n    return changes\n")
    wrapper.body[0].body[0] = matches[0]
    namespace = {}
    exec(compile(ast.fix_missing_locations(wrapper), "<baseline-summary>", "exec"), namespace)
    return namespace["summary"]


def profile_case(cp, world, args, summary, label):
    kernel_samples = []
    kernel_digests = set()
    for _ in range(5):
        with paused_cyclic_gc():
            t, c = time.perf_counter_ns(), time.thread_time_ns()
            developed, recovered = sporting.develop_and_recover(cp, world, **args)
            cpu, wall = time.thread_time_ns()-c, time.perf_counter_ns()-t
        kernel_samples.append({"cpu_ns": cpu, "wall_ns": wall})
        kernel_digests.add(digest((developed, recovered)))
    assert len(kernel_digests) == 1
    projection = SimpleNamespace(completed_players=cp.players, recovered_players=recovered)
    wanted = summary(projection)
    changed_pairs = [(a, b) for a, b in zip(cp.players, recovered) if a != b]
    assert len(changed_pairs) == len(wanted)
    same_identity = sum(a.attributes is b.attributes for a, b in changed_pairs)
    same_value = sum(a.attributes == b.attributes for a, b in changed_pairs)
    pair_comparisons = sum(min(len(a.attributes), len(b.attributes)) for a, b in changed_pairs)
    changed_attributes = sum(r["changed_attributes"] for r in wanted)
    assert 0 <= same_identity <= same_value <= len(wanted)
    assert same_value == sum(r["changed_attributes"] == 0 for r in wanted)
    assert all(len(a.attributes) == len(b.attributes) == 57 for a, b in changed_pairs)
    wanted_digest = canonical_hash(wanted)
    samples = []
    for _ in range(5):
        # Same GC discipline as production request preparation. Hashing and
        # validation of the returned rows are excluded from the timed loop.
        with paused_cyclic_gc():
            t, c = time.perf_counter_ns(), time.thread_time_ns()
            for __ in range(20):
                rows = summary(projection)
            cpu, wall = time.thread_time_ns()-c, time.perf_counter_ns()-t
        assert rows == wanted and canonical_hash(rows) == wanted_digest
        samples.append({"cpu_ns_per_summary": cpu/20, "wall_ns_per_summary": wall/20})
    kernel_cpu = statistics.median(r["cpu_ns"] for r in kernel_samples)
    summary_cpu = statistics.median(r["cpu_ns_per_summary"] for r in samples)
    return {
        "scenario": label, "width": cp.week.calendar.weeks_per_year,
        "offset": cp.week.calendar.season_start_year_week, "players": len(cp.players),
        "changed_rows": len(wanted), "same_attribute_identity": same_identity,
        "same_attribute_value": same_value, "attribute_pair_comparisons": pair_comparisons,
        "changed_attributes": changed_attributes, "summary_sha256": wanted_digest,
        "kernel_sha256": next(iter(kernel_digests)), "kernel_samples": kernel_samples,
        "summary_samples": samples, "kernel_cpu_median_ns": kernel_cpu,
        "summary_cpu_median_ns": summary_cpu,
        "summary_cpu_percent_of_kernel": 100*summary_cpu/kernel_cpu,
        "timed_summaries": 100, "timed_kernel_calls": 5,
    }


def main():
    root = Path.cwd().resolve()
    for module in (native, sporting):
        assert Path(module.__file__).resolve().is_relative_to(root / "src")
    summary = exact_summary()
    results = []
    for width, offset in ((52, 35), (61, 37), (80, 80)):
        cp, world, args = fixture(width, offset, 1040)
        results.append(profile_case(cp, world, args, summary, "default"))
        # Explicit valid provisional policy for an intentionally separate
        # recovery-only sensitivity case. Never infer its real frequency.
        body = args["policy"].model_dump(mode="json")
        body.update(annual_change_basis_points=0, annual_form_influence_basis_points=0)
        policy = type(args["policy"]).model_validate_json(json.dumps(body))
        results.append(profile_case(cp, world, {**args, "policy": policy}, summary, "recovery_only"))
    print("EXPERIMENT03_SUMMARY_PROFILE " + json.dumps(results, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
