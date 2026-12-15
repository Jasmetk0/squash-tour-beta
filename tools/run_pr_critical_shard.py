"""Run one deterministic module partition of the existing PR-critical selection."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from hashlib import sha256
from math import isfinite
from pathlib import Path

import pytest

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


# Runs 49136437274 and 49137787578 were measured before the storage seed
# became session-scoped. Each contributing module paid for one setup then.
# Estimates only affect placement. Pytest owns fixture lifetime and isolation.
SHARED_SETUP_SECONDS = {
    "prepared_slots": 41.855,
    "storage_fault_seed": 42.441,
}


# The #2192 roster predates discovery of this second test root. A config
# change or a collection hook could remove these cases from every shard
# and the reference together. Additions and reordering are allowed.
EARTH_AUDIT = "tools/tests/test_audit_earth_packages.py"
REQUIRED_EARTH_CASES = frozenset({
    "test_complete_fixture_is_read_only",
    "test_population_value_must_be_nonnegative_integer[True]",
    "test_population_value_must_be_nonnegative_integer[-1]",
    "test_population_value_must_be_nonnegative_integer[1.5]",
    "test_population_value_must_be_nonnegative_integer[100]",
    "test_population_value_must_be_nonnegative_integer[None]",
    "test_missing_population_year_map_never_counts_as_complete",
    "test_invalid_rating_or_nonfinite_json_is_rejected[True]",
    "test_invalid_rating_or_nonfinite_json_is_rejected[0]",
    "test_invalid_rating_or_nonfinite_json_is_rejected[11]",
    "test_invalid_rating_or_nonfinite_json_is_rejected[5.55]",
    "test_invalid_rating_or_nonfinite_json_is_rejected[nan]",
    "test_invalid_rating_or_nonfinite_json_is_rejected[inf]",
    "test_missing_index_and_wrong_shape_are_explicit_errors",
    "test_duplicate_ids_invalid_path_missing_history_and_years",
    "test_duplicate_json_year_keys_are_rejected",
    "test_cli_executes_with_current_python",
})


def require_earth_audit(cases: dict[str, list[str]]) -> None:
    collected = {node.removeprefix(EARTH_AUDIT + "::") for node in cases.get(EARTH_AUDIT, [])}
    lost = REQUIRED_EARTH_CASES - collected
    if lost:
        raise RuntimeError(f"Missing reviewed tool cases in {EARTH_AUDIT}: {sorted(lost)}")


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
) -> tuple[set[str], ...]:
    """Place complete modules on independent runners, largest estimated cost first."""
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
    return allocated


def module_ids_digest(nodes: list[str]) -> str:
    """Bind a timing hint to ordered cases, including exact parameter IDs."""
    payload = json.dumps(nodes, ensure_ascii=True, separators=(",", ":"))
    return sha256(payload.encode("ascii")).hexdigest()


def unique_fields(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate key in timing evidence")
    return values


def read_weights(path: Path) -> dict[str, tuple[int, float, str]]:
    """Load reviewed cost hints. Corrupt input must never look like a passing job."""
    weights = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if type(weights["schema_version"]) is not int or weights["schema_version"] != 2:
        raise ValueError(f"Unsupported shard timing schema in {path}")
    if not isinstance(weights["measurements"], dict) or not weights["measurements"]:
        raise ValueError("Missing module measurements")
    values = {}
    for module, (count, seconds, digest) in weights["measurements"].items():
        if type(count) is not int or count < 1:
            raise ValueError(f"Invalid critical case count for {module}")
        if type(seconds) not in (int, float) or not isfinite(seconds) or seconds <= 0:
            raise ValueError(f"Invalid critical timing for {module}")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError(f"Invalid critical case fingerprint for {module}")
        values[module] = count, seconds, digest
    return values


def matching_costs(
    case_ids: dict[str, list[str]],
    weights: dict[str, tuple[int, float, str]],
) -> dict[str, tuple[int, float]]:
    """Changed or unknown cases retain the ordinary fallback estimate."""
    return {
        module: (count, seconds)
        for module, (count, seconds, digest) in weights.items()
        if module in case_ids and len(case_ids[module]) == count
        and module_ids_digest(case_ids[module]) == digest
    }


class CriticalPartition:
    def __init__(
        self, *, partition: int, partitions: int, audit: bool,
        measured: dict[str, tuple[int, float]] | None = None,
        weights: dict[str, tuple[int, float, str]] | None = None,
    ) -> None:
        self.weights = weights
        self.partition = partition
        self.partitions = partitions
        self.audit = audit
        self.measured = measured
        self.selection_size = None
        self.partition_counts: list[int] = []
        self.session = None
        self.planned_items = ()
        self.planned_ids = ()
        self.started = 0
        self.finished = 0

    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_finish(self, session: pytest.Session) -> None:
        # Collection and the existing PR/marker selectors have finished here.
        allocation = self.plan(session)
        self.session = session
        self.planned_items = tuple(session.items)
        if not self.audit:
            group = allocation[self.partition]
            self.planned_items = tuple(
                item for item in session.items if item.nodeid.split("::", 1)[0] in group
            )
        self.planned_ids = tuple(item.nodeid for item in self.planned_items)
        if not self.audit:
            apply_partition(session, group)
        self.verify_items()

    def plan(self, session):
        if len({item.nodeid for item in session.items}) != len(session.items):
            raise RuntimeError("Duplicate critical test ID before planning")
        cases = defaultdict(list)
        for item in session.items:
            cases[item.nodeid.split("::", 1)[0]].append(item.nodeid)
        if self.audit:
            require_earth_audit(cases)
        modules = Counter({module: len(nodes) for module, nodes in cases.items()})
        measured = self.measured
        if self.weights is not None:
            measured = matching_costs(cases, self.weights)
            print(f"Critical weights: {len(measured)} of {len(modules)} modules match measured IDs")
        consumers = shared_consumers(session.items) if measured is not None else None
        allocation = assign_modules(modules, self.partitions, measured=measured, consumers=consumers)
        totals = [sum(modules[module] for module in group) for group in allocation]
        if sum(totals) != len(session.items) or set().union(*allocation) != set(modules):
            raise RuntimeError("The partition plan does not cover the critical selection")
        self.selection_size = len(session.items)
        self.partition_counts = totals
        print(f"Critical selection: {self.selection_size}; partition counts: {json.dumps(totals)}")
        return allocation

    def verify_items(self):
        if self.session is None:
            raise RuntimeError("The critical planner did not receive a selection")
        items = self.session.items
        if tuple(item.nodeid for item in items) != self.planned_ids:
            raise RuntimeError("Critical cases or order changed after planning")
        if any(old is not new for old, new in zip(self.planned_items, items)):
            raise RuntimeError("Critical test item replaced after planning")

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        # A later collection_finish hook could replace cases without changing
        # the count. Detect drift before pytest starts any expensive work.
        self.verify_items()

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_protocol(self, item):
        # Also defend against temporary replacement inside the test loop.
        if self.started >= len(self.planned_items) or self.planned_items[self.started] is not item:
            raise RuntimeError("Critical test execution differs from the planned items")
        if item.nodeid != self.planned_ids[self.started]:
            raise RuntimeError("Critical test execution differs from the planned IDs")
        self.started += 1

    def pytest_runtest_logreport(self, report):
        # A firstresult plugin can return success without running the usual
        # protocol. Require one teardown for every item, including real skips.
        if report.when != "teardown" or isinstance(report, getattr(pytest, "SubtestReport", ())):
            return
        if self.finished >= self.started or self.planned_ids[self.finished] != report.nodeid:
            raise RuntimeError("Unexpected critical teardown order")
        self.finished += 1

    def checked_result(self, status, telemetry_dir):
        if status not in (pytest.ExitCode.OK, pytest.ExitCode.NO_TESTS_COLLECTED):
            return int(status)
        self.verify_items()
        if not self.selection_size:
            raise RuntimeError("Empty original critical selection")
        expected = 0 if self.audit else len(self.planned_items)
        if self.started != expected or self.finished != expected:
            raise RuntimeError("Incomplete critical execution")
        if telemetry_dir is not None:
            verify_recorded_ids(telemetry_dir, self.planned_ids)
        # Only an intentionally empty partition may report no tests.
        if status == pytest.ExitCode.NO_TESTS_COLLECTED and not self.audit and not self.planned_ids:
            return 0
        return int(status)


def verify_recorded_ids(directory, planned_ids):
    with (directory / "events.jsonl").open(encoding="utf-8") as events:
        selections = [tuple(row["node_ids"]) for row in map(json.loads, events) if row["kind"] == "selection"]
    if selections != [planned_ids]:
        raise RuntimeError("Recorded selection differs from the critical plan")


def apply_partition(session: pytest.Session, modules: set[str]) -> None:
    selected, deselected = [], []
    for item in session.items:
        module = item.nodeid.split("::", 1)[0]
        (selected if module in modules else deselected).append(item)
    session.config.hook.pytest_deselected(items=deselected)
    session.items[:] = selected


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--partition", type=int, default=0)
    parser.add_argument("--partitions", type=int, default=13, help="number of critical partitions (default: 13)")
    parser.add_argument("--audit", action="store_true", help="collect unpartitioned and print the plan")
    parser.add_argument("--github-output", type=Path, help="write the non-empty matrix in audit mode")
    parser.add_argument("--telemetry-dir", type=Path, help="write pytest timing JSON and JSONL")
    parser.add_argument("--legacy-weights", action="store_true", help="use pre-experiment shard weights")
    args = parser.parse_args()
    if args.github_output and not args.audit:
        parser.error("--github-output requires --audit")
    if not 0 <= args.partition < args.partitions:
        parser.error("--partition must be a zero-based index within --partitions")
    return args


def write_matrix(path: Path, partition_counts: list[int]) -> None:
    active = [index for index, count in enumerate(partition_counts) if count]
    with path.open("a", encoding="utf-8") as output:
        output.write(f"partitions={json.dumps(active)}\n")


def main() -> int:
    args = parse_args()
    path = Path(__file__).with_name("fast_ci_observed_module_seconds.json")
    plugin = CriticalPartition(
        partition=args.partition, partitions=args.partitions, audit=args.audit,
        weights=None if args.legacy_weights else read_weights(path),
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
        result = telemetry.run(pytest_args, plugins=[plugin])
    result = plugin.checked_result(result, args.telemetry_dir)
    if result == pytest.ExitCode.OK and args.github_output:
        write_matrix(args.github_output, plugin.partition_counts)
    return int(result)


if __name__ == "__main__":
    raise SystemExit(main())
