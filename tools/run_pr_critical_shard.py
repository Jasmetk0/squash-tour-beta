"""Run one deterministic partition of the existing PR-critical selection."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path

import pytest

if __package__:
    from .verify_critical_matrix import ordered_node_digest
    from .critical_split_policy import REVIEWED_SPLIT_CASES, REVIEWED_SPLIT_SHA256, _SPLIT_FIXTURES
    from .critical_split_policy import reviewed_split_source_matches as _reviewed_split_source_matches
    from .run_pr_critical_lanes import runner_groups
else:
    from verify_critical_matrix import ordered_node_digest
    from critical_split_policy import REVIEWED_SPLIT_CASES, REVIEWED_SPLIT_SHA256, _SPLIT_FIXTURES
    from critical_split_policy import reviewed_split_source_matches as _reviewed_split_source_matches
    from run_pr_critical_lanes import runner_groups


# Partitions run side by side on one standard four-CPU runner. The fourth CPU
# absorbs the child processes, SQLite and the operating system. ci.yml uploads
# exactly this many telemetry artifacts from every runner.
RUNNER_LANES = 3

# Rounded observed module durations from backend jobs 146058675235 and
# 146377302314. Estimates affect balance only, never selection or coverage.
MODULE_SECONDS = {
    "tests/api/test_atp_knockout_schedule_preview.py": 165,
    "tests/api/test_atp_next_gen_edition.py": 385,
    "tests/api/test_atp_qualification_saved_versions.py": 50,
    "tests/api/test_calendar_continuation_flow.py": 195,
    "tests/api/test_calendar_followup_eight_knockout_flow.py": 465,
    "tests/api/test_calendar_followup_eight_scored_knockout_flow.py": 630,
    "tests/api/test_calendar_followup_knockout_flow.py": 275,
    "tests/api/test_calendar_followup_scored_knockout_flow.py": 285,
    "tests/api/test_calendar_global_slots.py": 90,
    "tests/api/test_calendar_initial_pool_preview.py": 180,
    "tests/api/test_calendar_initial_world_adoption.py": 220,
    "tests/api/test_calendar_knockout_awards_flow.py": 140,
    "tests/api/test_calendar_knockout_health_flow.py": 185,
    "tests/api/test_calendar_native_tournament_result_closure_flow.py": 1110,
    "tests/api/test_calendar_opening_knockout_flow.py": 65,
    "tests/api/test_calendar_population_sporting_checkpoint.py": 170,
    "tests/api/test_calendar_prospect_birth_admission_http.py": 150,
    "tests/api/test_calendar_signed_knockout_standings_flow.py": 285,
    "tests/api/test_calendar_sporting_horizon_extension.py": 255,
    "tests/api/test_calendar_sporting_inspection_reads.py": 65,
    "tests/api/test_calendar_sporting_week_flow.py": 240,
    "tests/api/test_calendar_tour_save_fast_path.py": 100,
    "tests/api/test_earth_world_run_acceptance.py": 670,
    "tests/api/test_legacy_fork_root_archive_api.py": 120,
    "tests/api/test_materialized_fork_audit_api.py": 60,
    "tests/api/test_native_fork_baseline_preparation.py": 70,
    "tests/api/test_real_engine_group_tie_http.py": 50,
    "tests/api/test_saved_v2_digest_reuse_http.py": 85,
    "tests/api/test_saved_v2_http.py": 330,
    "tests/application/test_authoritative_wild_card_assignment.py": 140,
    "tests/application/test_earth_realism_audit.py": 160,
    "tests/application/test_earth_world_package_run_integration.py": 890,
    "tests/application/test_fifa_2023_ranking_outcome_validation.py": 100,
    "tests/application/test_fifa_calibration_review_export.py": 180,
    "tests/application/test_fifa_competition_outcome_review.py": 150,
    "tests/application/test_fifa_country_calibration_signals.py": 95,
    "tests/application/test_fifa_country_evidence_index.py": 220,
    "tests/application/test_fifa_dimension_evidence_scores.py": 95,
    "tests/application/test_fifa_dimension_evidence_v2_review.py": 185,
    "tests/application/test_fifa_dimension_score_prototype_audit.py": 95,
    "tests/application/test_fifa_prototype_signal_audit.py": 75,
    "tests/application/test_fifa_structural_dimension_evidence.py": 185,
    "tests/application/test_fifa_structural_feature_hypotheses.py": 95,
    "tests/application/test_fifa_structural_features_heldout.py": 95,
    "tests/application/test_fifa_structural_features.py": 150,
    "tests/application/test_full_simulation_boundary_targets.py": 100,
    "tests/application/test_official_run_full_season_acceptance.py": 110,
    "tests/application/test_saved_revision_history.py": 50,
    "tests/application/test_scheduled_knockout_results.py": 55,
    "tests/application/test_single_tournament_saved_revision_fork.py": 210,
    "tests/infrastructure/test_native_save_profiling.py": 420,
}


# Qualified run 50364748188 attempt 1: median observed session seed setup.
# Recalibrated module costs are normalized to one standalone setup per consumer.
# Estimates only affect placement. Pytest owns fixture lifetime and isolation.
SHARED_SETUP_SECONDS = {
    "prepared_slots": 47.717,
    "storage_fault_seed": 54.27,
}


def reviewed_split_source_matches(module):
    return _reviewed_split_source_matches(module, source_hashes=REVIEWED_SPLIT_SHA256)

def placement_units(items, measured):
    """Use exact case IDs only for a reviewed, currently measured isolated module."""
    by_module = defaultdict(list)
    units = {}
    for item in items:
        module = item.nodeid.split("::", 1)[0]
        units[item.nodeid] = module
        if module in REVIEWED_SPLIT_CASES:
            by_module[module].append(item)
    if measured is None:
        return units
    for module, members in by_module.items():
        expected = REVIEWED_SPLIT_CASES[module]
        if (len(members) != len(expected) or {item.nodeid for item in members} != expected
                or not reviewed_split_source_matches(module)):
            continue
        if not all(
            item.nodeid in measured and measured[item.nodeid][0] == 1
            and measured[item.nodeid][1] > 0
            and "tmp_path" in getattr(item, "fixturenames", ())
            and set(item.fixturenames) <= _SPLIT_FIXTURES
            for item in members
        ):
            continue
        for item in members:
            units[item.nodeid] = item.nodeid
    return units


def shared_consumers(items) -> dict[str, set[str]]:
    """Use pytest's resolved dependencies, including transitive fixtures."""
    groups = {name: set() for name in SHARED_SETUP_SECONDS}
    for item in items:
        for name in groups.keys() & set(getattr(item, "fixturenames", ())):
            groups[name].add(item.nodeid.split("::", 1)[0])
    return groups


def measured_batches(costs, consumers, partitions, calibrated):
    """Keep profitable SQLite consumers together if they fit a balanced shard."""
    remaining = set(costs)
    target = sum(costs.values()) / partitions
    for fixture, setup in SHARED_SETUP_SECONDS.items():
        modules = tuple(sorted(remaining.intersection(consumers.get(fixture, ()), calibrated)))
        if len(modules) < 2 or any(costs[path] <= setup for path in modules):
            continue
        seconds = sum(costs[path] for path in modules) - (len(modules) - 1) * setup
        if seconds <= target:
            remaining.difference_update(modules)
            yield seconds, modules
    for path in remaining:
        yield costs[path], (path,)


def assign_modules(
    test_modules: Counter[str],
    partitions: int,
    *,
    measured: dict[str, tuple[int, float]] | None = None,
    consumers: dict[str, set[str]] | None = None,
    estimated_loads: list[float] | None = None,
) -> tuple[set[str], ...]:
    """Place whole modules or explicitly reviewed case units, largest estimated cost first."""
    if partitions < 1:
        raise ValueError("the partition count must be positive")

    def estimated_seconds(module: str) -> float:
        cases = test_modules[module]
        observed = measured.get(module) if measured is not None else None
        if observed is not None and observed[0] == cases:
            return max(observed[1], 0.001)
        return max(cases, MODULE_SECONDS.get(module, 0))

    allocated: tuple[set[str], ...] = tuple(set() for _ in range(partitions))
    load = [0] * partitions
    costs = {path: estimated_seconds(path) for path in sorted(test_modules)}
    calibrated = {path for path, (cases, _) in (measured or {}).items() if test_modules.get(path) == cases}
    batches = measured_batches(costs, consumers or {}, partitions, calibrated)
    for seconds, modules in sorted(batches, key=lambda batch: (-batch[0], batch[1])):
        target = min(range(partitions), key=lambda index: (load[index], index))
        allocated[target].update(modules)
        load[target] += seconds
    if estimated_loads is not None:
        estimated_loads[:] = load
    return allocated


class CriticalPartition:
    def __init__(
        self, *, partition: int, partitions: int, audit: bool,
        measured: dict[str, tuple[int, float]] | None = None,
    ) -> None:
        self.partition = partition
        self.partitions = partitions
        self.audit = audit
        self.measured = measured
        self.selection_size = None
        self.partition_counts: list[int] = []
        self.partition_node_sha256: list[str] = []
        self.partition_estimated_seconds: list[float] = []
        self.expected_plan = None

    def require_collection_plan(self, counts, digests):
        self.expected_plan = (tuple(counts), tuple(digests))

    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_finish(self, session: pytest.Session) -> None:
        # Collection and the existing PR/marker selectors have finished here.
        units = placement_units(session.items, self.measured)
        modules = Counter(units[item.nodeid] for item in session.items)
        consumers = shared_consumers(session.items) if self.measured is not None else None
        allocation = assign_modules(modules, self.partitions, measured=self.measured, consumers=consumers,
                                    estimated_loads=self.partition_estimated_seconds)
        totals = [sum(modules[module] for module in group) for group in allocation]
        if sum(totals) != len(session.items) or set().union(*allocation) != set(modules):
            raise RuntimeError("The partition plan does not cover the critical selection")
        self.selection_size = len(session.items)
        self.partition_counts = totals
        # Derive the exact ordered plan from all collected IDs, before deselection.
        owner = {module: index for index, group in enumerate(allocation) for module in group}
        ordered = [[] for _ in allocation]
        for item in session.items:
            node_id = item.nodeid
            ordered[owner[units[node_id]]].append(node_id)
        self.partition_node_sha256 = [ordered_node_digest(nodes) for nodes in ordered]
        if self.expected_plan is not None and (
            tuple(totals), tuple(self.partition_node_sha256)
        ) != self.expected_plan:
            raise ValueError("Partition plan differs from verified collection reference before test execution")
        print(f"Critical selection: {self.selection_size}; partition counts: {json.dumps(totals)}")
        if not self.audit:
            apply_partition(session, allocation[self.partition], units=units)


def apply_partition(session: pytest.Session, modules: set[str], *, units=None) -> None:
    selected, deselected = [], []
    for item in session.items:
        unit = item.nodeid.split("::", 1)[0] if units is None else units[item.nodeid]
        (selected if unit in modules else deselected).append(item)
    session.config.hook.pytest_deselected(items=deselected)
    session.items[:] = selected


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partition", type=int, default=0)
    parser.add_argument("--partitions", type=int, default=18, help="number of critical partitions (default: 18)")
    parser.add_argument("--audit", action="store_true", help="collect unpartitioned and print the plan")
    parser.add_argument("--github-output", type=Path, help="write the non-empty matrix in audit mode")
    parser.add_argument("--telemetry-dir", type=Path, help="write pytest timing JSON and JSONL")
    parser.add_argument("--collection-reference", type=Path,
                        help="qualify the live runner against the same-run collection before pytest")
    parser.add_argument("--legacy-weights", action="store_true", help="use pre-experiment shard weights")
    args = parser.parse_args()
    if args.github_output and not args.audit:
        parser.error("--github-output requires --audit")
    if args.collection_reference is not None and (args.audit or args.telemetry_dir is None):
        parser.error("--collection-reference requires execution telemetry")
    if (os.environ.get("GITHUB_JOB") == "backend-critical-shards"
            and os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
            and args.collection_reference is None):
        parser.error("Live critical shards require --collection-reference")
    if not 0 <= args.partition < args.partitions:
        parser.error("--partition must be a zero-based index within --partitions")
    return args


def write_matrix(path: Path, partition_counts: list[int]) -> None:
    active = [index for index, count in enumerate(partition_counts) if count]
    with path.open("a", encoding="utf-8") as output:
        output.write(f"partitions={json.dumps(active)}\n")
        output.write(f"runners={json.dumps(runner_groups(active, RUNNER_LANES))}\n")


def main() -> int:
    args = parse_args()
    measured = None
    if not args.legacy_weights:
        weights_path = Path(__file__).with_name("fast_ci_observed_module_seconds.json")
        weights = json.loads(weights_path.read_text(encoding="utf-8"))
        if weights["schema_version"] != 1:
            raise ValueError(f"Unsupported shard timing schema in {weights_path}")
        measured = {module: (cases, seconds) for module, (cases, seconds) in weights["measurements"].items()}
        case_weights = {case: (cases, seconds) for case, (cases, seconds) in weights.get("case_measurements", {}).items()}
        if measured.keys() & case_weights.keys():
            raise ValueError("Overlapping module and case timing keys")
        print(f"Critical weights: {len(measured)} observed modules, {len(case_weights)} reviewed case timings "
              f"from baseline run {weights['source_run']}")
        calibration = weights.get("ordinary_template_calibration")
        if calibration:
            runs = [source["run"] for source in calibration["sources"]]
            print(f"Ordinary template timings from Fast CI runs {runs}")
        measured.update(case_weights)
    plugin = CriticalPartition(
        partition=args.partition, partitions=args.partitions, audit=args.audit, measured=measured,
    )
    pytest_args = ["-o", "addopts=", "-m", "pr_critical", "--maxfail=1", "--durations=10"]
    pytest_args.extend(("--collect-only", "-qq") if args.audit else ("-v",))
    if args.telemetry_dir is None:
        result = pytest.main(pytest_args, plugins=[plugin])
    else:
        # The direct script puts tools/ on sys.path. Keep ordinary imports and
        # runs of the planner independent of optional telemetry.
        from pytest_telemetry import PytestTelemetry

        telemetry = PytestTelemetry(
            args.telemetry_dir, partition=args.partition, partitions=args.partitions,
            audit=args.audit,
        )
        result = telemetry.run(pytest_args, plugins=[plugin], collection_reference=args.collection_reference)
    if result == pytest.ExitCode.OK and args.github_output:
        write_matrix(args.github_output, plugin.partition_counts)
    if result == pytest.ExitCode.NO_TESTS_COLLECTED and plugin.selection_size:
        # Keep pytest's no-tests error for an empty original selection.
        return 0
    return int(result)


if __name__ == "__main__":
    raise SystemExit(main())
