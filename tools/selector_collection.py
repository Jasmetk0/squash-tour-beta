"""Record complete pytest selections for the disposable selector audit."""

from __future__ import annotations

import json
import sys
from contextlib import redirect_stdout
from io import StringIO
from typing import NamedTuple

import pytest

from tools.pytest_telemetry import require_seed

OUTCOME = "tests/domain/test_match_result_outcome_integrity.py"
TOURNAMENT = "tests/domain/test_tournament_config.py"
EARTH = "tools/tests/test_audit_earth_packages.py"
PROVIDER = "tests/api/test_storage_fault_resilience_http.py"
CONSUMERS = (
    "tests/api/test_crash_phase_recovery_http.py",
    "tests/api/test_resilience_v2_commit_boundary_http.py",
    "tests/api/test_resilience_v2_crash_operations_http.py",
)

# The reviewed Fast CI witness predates the Earth root and covers only
# pr_critical cases. Keep the two additional explicit probes independent of
# collection. Both sides of a comparison can inherit the same bad filter.
UNMARKED_TOURNAMENT = frozenset({
    "test_templates_load_correctly",
    "test_season_calendar_loads_correctly",
    "test_multiple_tournaments_can_exist_in_same_week",
    "test_template_reuse_across_multiple_events",
    "test_required_tournament_fields_are_validated",
    "test_tournament_template_config_rejects_duplicate_template_ids",
    *(f"test_calendar_season_cannot_be_untrusted_path_component[{value}]"
      for value in ("../../private", "True", "-1", "0", "10000")),
    "test_config_loader_rejects_symlink_source",
    "test_configuration_loader_rejects_traversal_even_to_json",
    "test_configuration_loader_rejects_symlinked_parent",
    *(f"test_untrusted_string_config_paths_rejected_before_filesystem_access[{value}]"
      for value in ("../../secrets.json", "/etc/passwd", "config/calendar/other.json",
                    "config/tournament_templates/../../private.json")),
    "test_configuration_loader_rejects_non_regular_directory",
    "test_custom_config_path_needs_explicit_trusted_root",
    "test_custom_config_path_cannot_escape_explicit_trusted_root",
    "test_custom_trusted_root_does_not_override_symlink_checks",
    "test_config_loader_rejects_symlinked_nested_directory",
    "test_config_loader_rejects_missing_file_inside_trusted_root",
})
CRITICAL_EARTH = frozenset({
    "test_complete_fixture_is_read_only",
    *(f"test_population_value_must_be_nonnegative_integer[{value}]"
      for value in ("True", "-1", "1.5", "100", "None")),
    "test_missing_population_year_map_never_counts_as_complete",
    *(f"test_invalid_rating_or_nonfinite_json_is_rejected[{value}]"
      for value in ("True", "0", "11", "5.55", "nan", "inf")),
    "test_missing_index_and_wrong_shape_are_explicit_errors",
    "test_duplicate_ids_invalid_path_missing_history_and_years",
    "test_duplicate_json_year_keys_are_rejected",
    "test_cli_executes_with_current_python",
})


class Case(NamedTuple):
    node_id: str
    fixtures: tuple[str, ...]
    markers: tuple[str, ...]


def signature(item) -> Case:
    """Retain resolved names in order. Never serialize fixture values."""
    return Case(item.nodeid, tuple(item.fixturenames), tuple(mark.name for mark in item.iter_markers()))


class Selection:
    def __init__(self, *, reject_skips=False):
        self.cases = []
        self.reject_skips = reject_skips
        self.incomplete = []

    def pytest_collectreport(self, report):
        unsupported = self.reject_skips and report.skipped
        if report.failed or unsupported:
            self.incomplete.append(report.nodeid)

    def pytest_sessionfinish(self, session, exitstatus):
        self.cases = []
        if exitstatus == 0 and not self.incomplete:
            self.cases = [signature(item) for item in session.items]


def _name(value):
    return isinstance(value, str) and bool(value.strip())


def _names(values):
    return isinstance(values, tuple) and all(_name(value) for value in values)


def checked_id(case):
    if not isinstance(case, Case) or not _name(case.node_id):
        raise ValueError("Invalid selector case or node ID")
    if not _names(case.fixtures) or not _names(case.markers):
        raise ValueError("Invalid selector fixture or marker names")
    return case.node_id


def require_sequence(cases):
    # Marker, fixture and explicit-path checks revisit the same ordered rows.
    # A one-shot iterator can otherwise be exhausted by the ID check alone.
    if type(cases) not in (list, tuple):
        raise ValueError("Expected an ordered, reusable selector sequence")


def validate(cases):
    require_sequence(cases)
    nodes = list(map(checked_id, cases))
    if not nodes or len(set(nodes)) != len(nodes):
        raise ValueError("Expected distinct non-empty node IDs")
    return nodes


def _read_case(row):
    if not isinstance(row, list) or len(row) != 3:
        raise ValueError("Expected a selector case triple")
    node, fixtures, markers = row
    if not all(isinstance(values, list) for values in (fixtures, markers)):
        raise ValueError("Expected arrays of fixture and marker names")
    return Case(node, tuple(fixtures), tuple(markers))


def read_selection(payload):
    if isinstance(payload, bytes):
        payload = payload.decode("utf-8")
    if not isinstance(payload, str):
        raise TypeError("Expected a JSON selection")
    rows = json.loads(payload)
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected a non-empty selection array")
    cases = [_read_case(row) for row in rows]
    validate(cases)
    return cases


def require_same(label, reference, candidate):
    old = validate(reference)
    new = validate(candidate)
    if reference == candidate:
        return
    missing, extra = sorted(set(old) - set(new)), sorted(set(new) - set(old))
    first = next((a.node_id for a, b in zip(reference, candidate) if a != b), "length")
    raise ValueError(
        f"{label} changed cases, order, fixtures or markers at {first}. "
        f"Missing {len(missing)} cases {missing[:5]}, unexpected {len(extra)} cases {extra[:5]}"
    )


def _critical_nodes(cases):
    nodes = set(validate(cases))
    if any("pr_critical" not in case.markers for case in cases):
        raise ValueError("Noncritical case in the pr_critical selection")
    for case in cases:
        require_seed(case.node_id, case.fixtures)
    return nodes


def require_default(critical):
    """Verify the locked Linux workflow's reference before the first edit."""
    from tools.verify_critical_matrix import check_collection

    check_collection(_critical_nodes(critical))


def _require_named(path, names, cases, *, marked):
    expected = {path + "::" + name for name in names}
    observed = {case.node_id for case in cases if ("pr_critical" in case.markers) == marked}
    missing = expected - observed
    if missing:
        raise ValueError(f"Missing reviewed cases with pr_critical={marked}: {sorted(missing)}")


def _require_paths(paths, explicit):
    validate(explicit)
    observed = set()
    for case in explicit:
        path, _, name = case.node_id.partition("::")
        if not _name(name):
            raise ValueError(f"Missing test name for {path}")
        observed.add(path)
    if observed != set(paths):
        raise ValueError(f"Expected explicit modules {paths}, collected {sorted(observed)}")


def in_module(cases, path):
    require_sequence(cases)
    return [case for case in cases if case.node_id.startswith(path + "::")]


def _compare_module(path, explicit, critical, *, allow_unmarked=False):
    expected = [case for case in in_module(explicit, path) if "pr_critical" in case.markers]
    observed = in_module(critical, path)
    if allow_unmarked and not any((expected, observed)):
        return
    require_same(f"{path} in default critical collection", expected, observed)


def require_domain(explicit, critical):
    """Protect both halves of the mixed marked and unmarked probe."""
    _require_paths((OUTCOME, TOURNAMENT), explicit)
    _require_named(TOURNAMENT, UNMARKED_TOURNAMENT, explicit, marked=False)
    _compare_module(OUTCOME, explicit, critical)
    _compare_module(TOURNAMENT, explicit, critical, allow_unmarked=True)


def require_storage(explicit, critical):
    """Match provider and each separate consumer, preserving per-file order."""
    _critical_nodes(explicit)
    paths = (PROVIDER, *CONSUMERS)
    _require_paths(paths, explicit)
    for path in paths:
        _compare_module(path, explicit, critical)


def require_tools(path, explicit, critical, roots):
    """Only the original tests-only configuration can omit the tools root."""
    _require_paths((path,), explicit)
    if not isinstance(roots, (list, tuple)) or not roots:
        raise ValueError("Invalid default pytest roots")
    if not all(map(_name, roots)):
        raise ValueError("Invalid default pytest roots")
    if tuple(roots) == ("tests",) and not in_module(critical, path):
        return
    _compare_module(path, explicit, critical)


def require_earth(explicit, critical, roots):
    require_tools(EARTH, explicit, critical, roots)
    _require_named(EARTH, CRITICAL_EARTH, explicit, marked=True)


def main(selectors):
    # The locked Linux audit cannot silently lose a skipped collector.
    # Local platforms can legitimately lack modules such as resource.
    strict = selectors[:1] == ["--require-complete-collection"]
    selection = Selection(reject_skips=strict)
    if strict:
        selectors = selectors[1:]
    # JSON comes from pytest items, independent of paths and terminal formatting.
    with redirect_stdout(StringIO()) as report:
        status = pytest.main(["-o", "addopts=", "--collect-only", "-q", *selectors], plugins=[selection])
    if status != 0:
        print(report.getvalue(), file=sys.stderr)
        return int(status)
    if selection.incomplete:
        raise ValueError(f"Incomplete pytest collection for {selection.incomplete}")
    validate(selection.cases)
    print(json.dumps(selection.cases, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
