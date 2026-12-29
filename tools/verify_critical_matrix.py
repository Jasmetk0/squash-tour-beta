"""Verify the executed critical matrix against its unpartitioned collection."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
from pathlib import Path
from sys import float_info

if __package__:
    from .critical_split_policy import approved_split_modules
else:
    from critical_split_policy import approved_split_modules

# Fast CI run 49381009552 is the audited minimum on the locked Linux path.
# A lower bound catches a collapsed selector. It cannot catch replacements.
MIN_CRITICAL = 5159
# v2: exact image; v3: actual host; v4: exact host + ordered plan;
# v5: v4 plus an independently verified witness for one reviewed kernel pair.
PLAN_SCHEMA = 5
ORDERED_SCHEMAS = (4, PLAN_SCHEMA)
WITNESS = Path(__file__).with_name("fast_ci_critical_witness.json")
# Fresh runs may add cases. Any intentional retirement or rename should be
# visible in a reviewed change to the roster and this independent pin.
WITNESS_SHA256 = "926a45598faf755de68125b8712007c3751fb0338d681767634ebd5041c621f5"

# These cases must remain selected. Only these phase/reason pairs may skip.
# A machine that can actually exercise a conditional case must still pass it.
PLANNED_SKIPS = {
    "tests/application/test_codeql_security_boundaries.py::test_package_evidence_rejects_real_windows_junction":
        ("setup", "windows_junction"),
    "tests/api/test_resilience_v3_verified_backup.py::test_backup_refuses_up_front_on_a_volume_that_is_too_small":
        ("call", "bounded_tmpfs"),
    "tests/api/test_resilience_v3_verified_backup.py::test_disk_filling_up_during_the_backup_is_a_real_enospc_and_publishes_nothing":
        ("call", "bounded_tmpfs"),
    "tests/api/test_resilience_v3_verified_backup.py::test_disk_filling_up_during_a_restore_leaves_no_partial_database":
        ("call", "bounded_tmpfs"),
    "tests/infrastructure/test_resilience_v3_desktop_backup.py::test_backup_volume_filling_up_publishes_nothing_and_names_the_cause":
        ("call", "bounded_tmpfs"),
}

# pytest collects these unittest loops as three parents. Their 17 different
# inputs are separate contracts even when the parent IDs stay unchanged.
# Values are the repr strings in SubtestReport.context.kwargs on locked pytest.
COUNTRY_HISTORY = "tests/domain/test_country_rating_history.py::CountryRatingHistoryTests::"
REVIEWED_SUBTESTS = {
    COUNTRY_HISTORY + "test_new_scale_rejects_false_precision_and_non_numbers": {
        "value=0", "value=10.1", "value=7.41", "value=True", "value='7.4'", "value=nan", "value=inf",
    },
    COUNTRY_HISTORY + "test_linear_v3_preserves_legacy_v2_and_derives_exact_evidence": {
        "year=1990", "year=1991", "year=1992", "year=1995", "year=1999", "year=2000", "year=1954", "year=2050",
    },
    COUNTRY_HISTORY + "test_both_builders_roundtrip_complete_history_and_preserve_base": {
        "world_id='fifa_earth'", "world_id='atp_earth'",
    },
}

# Gen II native product sentinels are additive to the immutable historical witness.
NATIVE_PORTFOLIO_REQUIRED = {
    "tests/api/test_gen2_native_entry_portfolio.py::test_portfolio_real_multi_edition_public_notice_decisions_and_play",
    "tests/api/test_gen2_native_entry_portfolio.py::test_concrete_same_venue_collision_keeps_both_draws_and_blocks_actual_slot",
}

# Sentinels catch coordinated losses from both the collection and execution.
# Never use this subset as the set of tests to run.
REQUIRED_CRITICAL = {
    *PLANNED_SKIPS,
    *REVIEWED_SUBTESTS,
    *NATIVE_PORTFOLIO_REQUIRED,
    "tests/api/test_gen2_internal.py::test_serial_result_bytes_are_exact_and_scoped",
    "tests/api/test_gen2_internal.py::test_serial_evidence_is_cleared_after_rejected_execution",
    "tests/api/test_gen2_internal.py::test_internal_serial_profile_has_an_explicit_rollback",
    "tests/api/test_saved_v2_digest_reuse_http.py::test_save_reuses_v2_digests_and_rejects_a_damaged_historical_node",
    "tests/api/test_saved_v2_digest_reuse_http.py::test_warm_tour_reads_do_not_materialize_every_historical_payload",
    "tests/api/test_saved_v2_http.py::test_v2_run_has_identical_logical_history_and_responses",
    "tests/api/test_saved_v2_http.py::test_stale_concurrent_save_is_rejected_and_writes_no_nodes",
    "tests/api/test_storage_fault_resilience_http.py::test_disk_full_during_execute_save_and_restore_rolls_back_and_exact_retry_matches_control",
    "tests/api/test_calendar_global_slots.py::test_save_reuses_only_an_unchanged_authenticated_sporting_component",
    "tests/application/test_admin_group_browser_ui_contract.py::test_group_setup_authorities_have_no_direct_http_post_bypass",
    "tests/application/test_earth_world_package_run_integration.py::test_fifa_earth_small_run_can_fork_and_continue_independently",
    "tests/domain/test_match_result_outcome_integrity.py::test_completed_match_winner_cannot_be_relabelled_without_changing_rallies",
    "tests/domain/test_match_engine_performance_equivalence.py::test_lazy_generator_draws_the_identical_sequence",
    *(f"tests/domain/test_calendar_official_ranking.py::test_W_expiry_across_season_and_exact_boundary[{width}]"
      for width in (52, 61, 80)),
    *(f"tests/api/test_calendar_native_tournament_result_closure_flow.py::test_close_native_eight_results_from_signed_saved_player_history[{width}]"
      for width in (52, 80)),
}


@dataclass(frozen=True)
class Proof:
    base: str
    checkout: str
    attempt: int
    lock: str
    schema_version: int = PLAN_SCHEMA

    def __post_init__(self):
        if type(self.schema_version) is not int or self.schema_version not in (2, 3, *ORDERED_SCHEMAS):
            raise ValueError("Invalid proof schema")
        if not valid_attempt(self.attempt) or not all(map(valid_sha, (self.base, self.checkout))):
            raise ValueError("Invalid proof identity")
        if not isinstance(self.lock, str) or not re.fullmatch(r"[a-f0-9]{64}", self.lock):
            raise ValueError("Invalid proof lock digest")


def commit_parents():
    # git rev-list can suppress parents at a shallow boundary.
    commit = subprocess.check_output(["git", "--no-replace-objects", "cat-file", "commit", "HEAD"])
    return [line[7:].decode() for line in commit.partition(b"\n\n")[0].splitlines()
            if line.startswith(b"parent ")]


def valid_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) is not None


def valid_attempt(value):
    return type(value) is int and value > 0


def action_id(value):
    """Keep the original spelling. A retry number like 01 must not become 1."""
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]*", value):
        raise ValueError("Expected a canonical positive GitHub Actions identifier")
    return value


def attempt_number(value):
    return int(action_id(value))


def checkout_proof(head, base, checkout, attempt):
    if not valid_attempt(attempt) or not all(map(valid_sha, (head, base, checkout))):
        raise ValueError("Missing or invalid PR identity")
    actual = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    if actual != checkout:
        raise ValueError("Unexpected tested checkout")
    parents = commit_parents()
    if parents != [base, head]:
        raise ValueError("Tested checkout does not merge this PR head into this event base")
    lock = Path(".github/requirements/fast-ci-linux.lock.txt").read_bytes()
    return Proof(base, checkout, attempt, sha256(lock).hexdigest())


def latest(directory: Path, label: str) -> Path:
    artifacts = list(directory.glob(f"pytest-{label}-attempt-*"))
    if not artifacts:
        raise ValueError(f"Missing telemetry for {label}")
    if any(not re.fullmatch(rf"pytest-{label}-attempt-[1-9][0-9]*", path.name) for path in artifacts):
        raise ValueError(f"Malformed artifact attempt for {label}")
    # Re-running failed jobs retains the artifacts of successful partitions.
    return max(artifacts, key=lambda path: int(path.name.rsplit("-", 1)[1]))


def check_fields(record, expected):
    for field, value in expected.items():
        if field not in record:
            raise ValueError(f"Unexpected {field} in critical telemetry")
        if type(record[field]) is not type(value) or record[field] != value:
            raise ValueError(f"Unexpected {field} in critical telemetry")


def check_identity(summary, source, partition, attempt):
    run, head, proof = source.run, source.head, source.proof
    mode = "collection" if partition is None else "execution"
    check_fields(summary, {
        "schema_version": proof.schema_version if proof else 1, "pr_head_sha": head, "mode": mode,
        "partition": partition, "exit_code": 0,
    })
    check_fields(summary["ci"], {"run_id": run})
    if proof:
        check_fields(summary["ci"], {
            "sha": proof.checkout, "run_attempt": str(attempt), "event_name": "pull_request",
            "workflow": "Fast CI", "job": "backend-preflight" if partition is None else "backend-critical-shards",
        })
        check_fields(summary, {"os": "Linux", "arch": "x86_64", "time_to_first_failure_seconds": None})
        check_fields(summary["identity"], {
            "checkout_sha": proof.checkout, "pr_base_sha": proof.base, "lock_sha256": proof.lock,
            "implementation": "CPython", "optimization": 0,
        })


HOST_COMPONENTS = ("platform", "python_native", "native_tools")


def valid_digest(value):
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def environment(summary):
    identity = summary["identity"]
    for field in ("installed_sha256", "settings_sha256"):
        if not valid_digest(identity.get(field)):
            raise ValueError(f"Invalid {field}")
    if not re.fullmatch(r"3\.11\.\d+", summary["python"]):
        raise ValueError("Fast CI requires CPython 3.11 for every critical shard")
    values = (summary["python"], summary["pytest"], summary["runner_image"], identity["sqlite"])
    if not nonempty_strings(values):
        raise ValueError("Missing runner identity")
    common = (summary["python"], summary["pytest"], identity["sqlite"],
              identity["installed_sha256"], identity["settings_sha256"])
    if summary["schema_version"] == 2:
        # Explicit offline schema-2 replay retains the historical exact-image rule.
        return (*common, summary["runner_image"])
    if summary["schema_version"] not in (3, *ORDERED_SCHEMAS):
        raise ValueError("Unsupported runner proof schema")
    # Keep the actual GitHub image label for provenance, but qualify the
    # runner by the observed host components, not by a rolling image label.
    if not re.fullmatch(r"[0-9]{8}\.[0-9]+\.[0-9]+", summary["runner_image"]):
        raise ValueError("Malformed runner image provenance")
    if summary["schema_version"] in ORDERED_SCHEMAS:
        try:
            date.fromisoformat(summary["runner_image"][:8])
        except ValueError:
            raise ValueError("Invalid runner image date") from None
    host = identity.get("host")
    if type(host) is not dict or set(host) != set(HOST_COMPONENTS):
        raise ValueError("Missing or incomplete host qualification")
    if not all(valid_digest(host[key]) for key in HOST_COMPONENTS):
        raise ValueError("Malformed host qualification")
    return (*common, *(host[key] for key in HOST_COMPONENTS))


def validate_report(row, strict):
    # Older subtest events did not carry the xfail field.
    if row.get("xfail", strict) is not False:
        raise ValueError(f"Unexpected xfail or xpass for {row['node_id']}")
    if row["kind"] == "subtest" and row["outcome"] != "passed":
        raise ValueError(f"Unsuccessful subtest for {row['node_id']}")
    if strict:
        validate_skip(row)


def validate_skip(row):
    node = row["node_id"]
    reason = row.get("skip_reason")
    if row["outcome"] == "skipped":
        if PLANNED_SKIPS.get(node) != (row["phase"], reason):
            raise ValueError(f"Unplanned skip for {node}")
    elif reason is not None:
        raise ValueError(f"Contradictory skip reason for {node}")


def unique_fields(pairs):
    record = dict(pairs)
    if len(record) != len(pairs):
        raise ValueError("Duplicate JSON field in critical evidence")
    return record


def invalid_constant(_value):
    raise ValueError("Non-finite JSON constant in critical evidence")


def decode_record(payload):
    record = json.loads(payload, object_pairs_hook=unique_fields, parse_constant=invalid_constant)
    if type(record) is not dict:
        raise ValueError("Expected a JSON object in critical evidence")
    return record


def check_stream(summary, digest, phases):
    outcomes = Counter(f"{phase}:{status}" for reports in phases.values() for phase, status in reports)
    check_fields(summary, {"events_sha256": digest.hexdigest(), "phase_outcomes": dict(outcomes)})
    if any(type(n) is not int for n in summary["phase_outcomes"].values()):
        raise ValueError("Expected integer phase counts in critical evidence")


def valid_seconds(value):
    # The producer accumulates durations in floats, even for integral JSON values.
    return type(value) in (float, int) and 0 <= value <= float_info.max


def collect_timing(row, elapsed):
    seconds = row.get("seconds")
    if not valid_seconds(seconds):
        raise ValueError("Invalid critical event duration")
    # Fixture and unittest subtest times are already in the enclosing phase.
    if row["kind"] == "phase":
        elapsed[row["node_id"]] += seconds


def check_module_measurements(measurements, nodes, elapsed, phases):
    if not valid_node_list(nodes):
        raise ValueError("Invalid measured selection")
    counts = Counter(node.split("::", 1)[0] for node in nodes)
    if type(measurements) is not dict or measurements.keys() != counts.keys():
        raise ValueError("Module timings differ from the selected modules")

    # Match the producer's two-stage summation order exactly, including on
    # a split module. Never round individual durations before comparing.
    seconds = defaultdict(float)
    completed = Counter()
    for node, duration in elapsed.items():
        module = node.split("::", 1)[0]
        seconds[module] += duration
        completed[module] += sum(phase == "teardown" for phase, _ in phases[node])
    for module, count in counts.items():
        sample = measurements[module]
        if (type(sample) is not list or len(sample) != 3
                or not valid_count(sample[0]) or not valid_count(sample[1])
                or not valid_seconds(sample[2])
                or sample != [count, completed[module], seconds[module]]):
            raise ValueError(f"Inconsistent critical measurements for {module}")


def read_events(path, summary, strict):
    phases = defaultdict(list)
    measured = strict and "module_measurements" in summary
    elapsed = defaultdict(float)
    nested = defaultdict(set)
    digest = sha256()
    with path.open("rb") as events:
        first = events.readline()
        digest.update(first)
        selection = decode_record(first)
        check_fields(selection, {"kind": "selection"})
        for line in events:
            digest.update(line)
            row = decode_record(line)
            consume_event(row, phases, nested, strict)
            if measured:
                collect_timing(row, elapsed)
    if strict:
        check_stream(summary, digest, phases)
        check_nested(phases, nested)
    if measured:
        check_module_measurements(summary["module_measurements"], selection["node_ids"], elapsed, phases)
    return selection["node_ids"], phases


def consume_event(row, phases, nested, strict):
    if row["kind"] == "fixture_setup":
        if strict and row.keys() != {"kind", "fixture", "scope", "owner_node_id", "seconds"}:
            raise ValueError("Malformed fixture timing record")
        return
    record_report(row, phases, strict)
    if strict and row["kind"] == "subtest":
        record_nested_input(row, nested)


def check_nested(phases, nested):
    for node in REVIEWED_SUBTESTS.keys() & phases.keys():
        missing = REVIEWED_SUBTESTS[node] - nested[node]
        if missing:
            raise ValueError(f"Missing reviewed nested inputs for {node}: {sorted(missing)}")


def record_nested_input(row, nested):
    # Reordering and new passing inputs are valid. A different input, or
    # another copy of a known one, cannot stand in for a missing contract.
    node, key = row["node_id"], row.get("reviewed_input")
    if key is None:
        return
    if not isinstance(key, str) or key not in REVIEWED_SUBTESTS.get(node, ()):
        raise ValueError(f"Invalid reviewed nested input for {node}")
    if key in nested[node]:
        raise ValueError(f"Duplicate reviewed nested input for {node}")
    nested[node].add(key)


def record_report(row, phases, strict):
    if row["kind"] not in ("phase", "subtest"):
        raise ValueError(f"Unexpected event {row['kind']}")
    validate_report(row, strict)
    node = row["node_id"]
    if node in phases and next(reversed(phases)) != node:
        raise ValueError(f"Non-contiguous reports for {node}")
    if row["kind"] == "phase":
        phases[node].append((row["phase"], row["outcome"]))
    else:
        require_active_parent(phases.get(node))


def require_active_parent(reports):
    if reports != [("setup", "passed")]:
        raise ValueError("Subtest outside parent call")


def valid_list(values):
    return isinstance(values, list) and bool(values)


def nonempty_strings(values):
    return all(isinstance(value, str) and value for value in values)


def valid_node_list(nodes):
    return valid_list(nodes) and nonempty_strings(nodes)


def selected_nodes(path, nodes, expected_count):
    if not valid_node_list(nodes):
        raise ValueError(f"Invalid selection in {path.name}")
    selected = set(nodes)
    if len(selected) != len(nodes):
        raise ValueError(f"Duplicate node ID within {path.name}")
    if type(expected_count) is not int or len(nodes) != expected_count:
        raise ValueError(f"Expected {expected_count} cases in {path.name}, received {len(nodes)}")
    return selected


def critical_witness():
    # Normalize checkout line endings. There is no update mode in the verifier.
    text = WITNESS.read_text(encoding="utf-8")
    if sha256(text.encode()).hexdigest() != WITNESS_SHA256:
        raise ValueError("Critical witness SHA-256 differs from its reviewed pin")
    record = decode_record(text)
    check_fields(record, {"schema_version": 1})
    nodes = record["node_ids"]
    if len(nodes) < MIN_CRITICAL or nodes != sorted(set(nodes)):
        raise ValueError("Incomplete, unsorted or duplicate critical witness")
    return set(nodes)


def check_collection(nodes, *, schema_version=PLAN_SCHEMA):
    # Explicit archival v2/v3 replays keep their original required roster.
    # Live assertions always use the current schema; the CLI has no downgrade switch.
    if type(schema_version) is not int or schema_version not in (2, 3, *ORDERED_SCHEMAS):
        raise ValueError("Invalid collection proof schema")
    required = REQUIRED_CRITICAL if schema_version in ORDERED_SCHEMAS else REQUIRED_CRITICAL - NATIVE_PORTFOLIO_REQUIRED
    witness = critical_witness()
    errors = []
    if len(nodes) < MIN_CRITICAL:
        errors.append(f"Critical collection below reviewed minimum of {MIN_CRITICAL} cases")
    missing = required - nodes
    if missing:
        errors.append(f"Missing required critical cases: {sorted(missing)}")
    lost = witness - nodes
    if lost:
        errors.append(f"Missing IDs from the reviewed critical witness (total {len(lost)})")
        errors.extend(f"- {node}" for node in sorted(lost))
    if errors:
        raise ValueError("\n".join(errors))
    print(f"Critical witness {WITNESS_SHA256} retained {len(witness)} IDs with {len(nodes - witness)} additions")


@dataclass(frozen=True)
class CriticalRun:
    """Bind all downloaded reports to one PR run and one trust level."""

    run: str
    head: str
    proof: Proof | None

    def __post_init__(self):
        if self.proof is not None:
            action_id(self.run)
            if not valid_sha(self.head):
                raise ValueError("Invalid PR head digest")

    def attempt_for(self, path, audit_only):
        if not self.proof:
            return None
        attempt = self.proof.attempt if audit_only else int(path.name.rsplit("-", 1)[1])
        if not 1 <= attempt <= self.proof.attempt:
            raise ValueError(f"Invalid attempt for {path.name}")
        return attempt

    def read_artifact(self, path, partition, *, audit_only=False):
        summary = decode_record((path / "summary.json").read_text(encoding="utf-8"))
        check_identity(summary, self, partition, self.attempt_for(path, audit_only))
        if partition is None and (summary.get("kernel_cohort_receipt") is not None
                                  or (path / "kernel-witness.xml").exists()):
            raise ValueError("Unexpected kernel witness in collection artifact")
        raw_nodes, phases = read_events(path / "events.jsonl", summary, self.proof is not None)
        nodes = selected_nodes(path, raw_nodes, summary["selected_cases"])
        if self.proof:
            check_plan(summary, partition, len(nodes))
        if partition is not None:
            check_fields(summary, {"cases_with_teardown_report": len(nodes)})
            if list(phases) != raw_nodes:
                raise ValueError(f"Incomplete or reordered execution in {path.name}")
        elif self.proof:
            check_collection_report(summary, phases, nodes)
        return raw_nodes, phases, summary

    def verify(self, directory, partitions):
        collection_path = latest(directory, "collection")
        audit, _, summary = self.read_artifact(collection_path, None)
        check_partition_indices(partitions, summary["partitions"])
        if self.proof:
            check_artifact_plan(directory, partitions, summary)
        results = {}
        modules = set()
        # The planner and verifier share the exact source pin and complete roster.
        # Historical v2/v3 and unreviewed modules keep the whole-module rule.
        split_modules = (approved_split_modules(audit)
                         if self.proof and self.proof.schema_version in ORDERED_SCHEMAS else frozenset())
        for index in partitions:
            path = latest(directory, f"shard-{index}")
            raw, phases, shard = self.read_artifact(path, index)
            check_fields(shard, {"partitions": summary["partitions"]})
            nodes = ordered_subset(raw, audit, path)
            if self.proof:
                compare_run(summary, shard, path, collection_path=collection_path)
                if self.proof.schema_version in ORDERED_SCHEMAS and (
                    ordered_node_digest(raw) != summary["partition_node_sha256"][index]
                ):
                    raise ValueError(f"Execution differs from audited ordered partition digest in {path.name}")
                check_whole_modules(nodes, modules, path, split_modules=split_modules)
            add_partition(results, nodes, phases)
        compare_selection(set(audit), results)
        return results


def check_collection_report(summary, phases, nodes):
    check_fields(summary, {"cases_with_teardown_report": 0})
    if phases:
        raise ValueError("Unexpected execution in the unpartitioned collection")
    check_collection(nodes, schema_version=summary["schema_version"])


def valid_count(value):
    return type(value) is int and value >= 0


def ordered_node_digest(nodes):
    return sha256(json.dumps(nodes, ensure_ascii=True, separators=(",", ":")).encode("ascii")).hexdigest()


def check_plan(summary, partition, selected):
    counts = summary["partition_counts"]
    if not valid_list(counts) or not all(map(valid_count, counts)):
        raise ValueError("Invalid critical partition counts")
    check_fields(summary, {"partitions": len(counts)})
    if selected != planned_count(counts, partition):
        raise ValueError("Selection and critical partition counts disagree")
    if summary.get("schema_version") in ORDERED_SCHEMAS:
        digests = summary.get("partition_node_sha256")
        if (type(digests) is not list or len(digests) != len(counts)
                or not all(valid_digest(digest) for digest in digests)
                or any((count == 0) != (digest == ordered_node_digest([]))
                       for count, digest in zip(counts, digests, strict=True))):
            raise ValueError("Missing or invalid ordered partition digests")


def planned_count(counts, partition):
    if partition is None:
        return sum(counts)
    if not valid_count(partition) or partition >= len(counts):
        raise ValueError("Shard outside its reported partition plan")
    return counts[partition]


def outcome(node, phases):
    match phases:
        case [("setup", "skipped"), ("teardown", "passed")]:
            return "skipped"
        case [("setup", "passed"), ("call", "passed" | "skipped" as result), ("teardown", "passed")]:
            return result
        case _:
            raise ValueError(f"Missing, duplicate or unsuccessful test phase for {node}: {phases}")


def add_partition(results, nodes, phases):
    overlap = nodes.intersection(results)
    if overlap:
        raise ValueError(f"Overlapping partitions: {sorted(overlap)[:5]}")
    for node in nodes:
        results[node] = outcome(node, phases[node])


def valid_partition_plan(count, partitions):
    return valid_count(count) and count > 0 and valid_list(partitions)


def check_partition_indices(partitions, count):
    if not valid_partition_plan(count, partitions):
        raise ValueError("Invalid partition plan")
    if not all(map(valid_count, partitions)) or max(partitions) >= count:
        raise ValueError("Invalid partition index")
    if sorted(set(partitions)) != partitions:
        raise ValueError("Duplicate or unordered partition indices")


def check_artifact_plan(directory, partitions, summary):
    active = [i for i, count in enumerate(summary["partition_counts"]) if count]
    if partitions != active:
        raise ValueError("Requested partitions differ from the audited plan")
    require_known_artifacts(directory, partitions)


def require_known_artifacts(directory, partitions):
    expected = {"pytest-collection", *(f"pytest-shard-{i}" for i in partitions)}
    present = {path.name.rpartition("-attempt-")[0] for path in directory.glob("pytest-*-attempt-*")}
    if not present <= expected:
        raise ValueError("Unexpected critical artifact outside the audited plan")


def ordered_subset(raw, audit, path):
    nodes = set(raw)
    if raw != [node for node in audit if node in nodes]:
        raise ValueError(f"Selection differs from the original ordering in {path.name}")
    return nodes


def require_environment_match(reference, current, label):
    check_fields(current, {"schema_version": reference["schema_version"]})
    expected, actual = environment(reference), environment(current)
    if expected != actual:
        fields = ("python", "pytest", "sqlite", "installed", "settings")
        fields += ("runner_image",) if reference["schema_version"] == 2 else tuple(
            f"host.{name}" for name in HOST_COMPONENTS
        )
        changed = [name for name, a, b in zip(fields, expected, actual, strict=True) if a != b]
        # Only reviewed component labels; never raw environment or runner paths.
        raise ValueError(f"Different execution environment for {label}: {', '.join(changed)}")


def normalized_environment(summary):
    """Only the live environment fields, not mutable timing/result fields."""
    return {key: summary[key] for key in ("schema_version", "identity", "python",
                                          "pytest", "runner_image", "os", "arch")}


def collection_binding(reference, path):
    return {"name": path.name, "events_sha256": reference["events_sha256"],
            "partition_counts": reference["partition_counts"],
            "partition_node_sha256": reference["partition_node_sha256"]}


def kernel_policy():
    # Lazy import avoids a cycle and allows the sparse aggregate to run without pytest.
    if __package__:
        from . import fast_ci_kernel_cohort
    else:
        import fast_ci_kernel_cohort
    return fast_ci_kernel_cohort


def compare_run(summary, shard, path, *, collection_path):
    check_fields(shard, {"partition_counts": summary["partition_counts"]})
    if summary["schema_version"] in ORDERED_SCHEMAS:
        if summary["partition_node_sha256"] != shard["partition_node_sha256"]:
            raise ValueError(f"Different audited ordered partition digests in {path.name}")
    receipt = shard.get("kernel_cohort_receipt")
    witness_path = path / "kernel-witness.xml"
    try:
        require_environment_match(summary, shard, path.name)
    except ValueError:
        # Never a fallback for failed cases, missing cohorts or old schemas.
        if (summary["schema_version"] != PLAN_SCHEMA or receipt is None
                or not witness_path.is_file()):
            raise
        with witness_path.open("rb") as stream:
            junit = stream.read(1024 * 1024 + 1)
        kernel_policy().verify_receipt(
            normalized_environment(summary), normalized_environment(shard),
            run=shard["ci"]["run_id"], attempt=shard["ci"]["run_attempt"],
            partition=shard["partition"], collection=collection_binding(summary, collection_path),
            junit=junit, receipt=receipt,
        )
    else:
        if receipt is not None or witness_path.exists():
            raise ValueError("Unexpected kernel witness on a matching execution environment")


@dataclass(frozen=True)
class CollectionReference:
    name: str
    counts: tuple[int, ...]
    digests: tuple[str, ...]
    kernel_receipt: dict | None = None
    kernel_junit: bytes | None = None


def verify_collection_reference(directory, source, current, partition, partitions, *, qualify_kernel=None):
    """Reject an incompatible live shard before importing/collecting its tests.

    Use the latest collection receipt from this exact run, including a retained
    successful preflight on partial retries. A corrupt/newer receipt must never
    fall back to an older success. Aggregation still independently checks all
    complete execution receipts and the collection.
    """
    proof = source.proof
    if proof is None or proof.schema_version != PLAN_SCHEMA:
        raise ValueError("A live schema-5 collection reference is required")
    check_fields(current, {"schema_version": PLAN_SCHEMA, "os": "Linux", "arch": "x86_64"})
    check_fields(current["identity"], {
        "checkout_sha": proof.checkout, "pr_base_sha": proof.base, "lock_sha256": proof.lock,
        "implementation": "CPython", "optimization": 0,
    })
    path = latest(directory, "collection")
    _, _, reference = source.read_artifact(path, None)
    check_fields(reference, {"partitions": partitions})
    if not valid_count(partitions) or not valid_count(partition):
        raise ValueError("Invalid live partition plan")
    if planned_count(reference["partition_counts"], partition) == 0:
        raise ValueError("Unplanned empty critical partition")
    receipt = junit = None
    try:
        require_environment_match(reference, current, f"shard-{partition} before pytest")
    except ValueError as mismatch:
        if qualify_kernel is None:
            raise
        # Reject any unreviewed host/input drift before running even the witness.
        left, right = normalized_environment(reference), normalized_environment(current)
        try:
            kernel_policy().require_reviewed_pair(left, right)
        except ValueError:
            raise mismatch from None
        context = {"run": source.run, "attempt": str(proof.attempt), "partition": partition,
                   "collection": collection_binding(reference, path)}
        receipt, junit = qualify_kernel(left, right, **context)
        kernel_policy().verify_receipt(left, right, **context, junit=junit, receipt=receipt)
    return CollectionReference(path.name, tuple(reference["partition_counts"]),
                               tuple(reference["partition_node_sha256"]), receipt, junit)


def check_whole_modules(nodes, modules, path, *, split_modules=frozenset()):
    batch = {node.split("::", 1)[0] for node in nodes} - split_modules
    if batch & modules:
        raise ValueError(f"Module split across partitions in {path.name}")
    modules.update(batch)


def verify(directory: Path, run: str, head: str, partitions: list[int]):
    """Analyse archived schema v1 only. CI always constructs a proven CriticalRun."""
    return CriticalRun(run, head, None).verify(directory, partitions)


def compare_selection(reference, results):
    missing = reference.difference(results)
    extra = results.keys() - reference
    if missing or extra:
        raise ValueError(
            f"Critical node mismatch: {len(missing)} missing {sorted(missing)[:5]}, "
            f"{len(extra)} unexpected {sorted(extra)[:5]}"
        )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--run", type=action_id, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--checkout", required=True)
    parser.add_argument("--attempt", type=attempt_number, required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--partitions", type=json.loads)
    mode.add_argument("--audit-only", action="store_true")
    parser.add_argument("--github-output", type=Path)
    args = parser.parse_args(argv)
    if args.audit_only and args.github_output is not None:
        parser.error("Matrix receipt requires verified execution, not collection")
    return args


def report(directory, results):
    payload = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    (directory / "results.json").write_bytes(payload)
    print(f"Critical coverage: {len(results)} distinct nodes, 0 overlaps, {dict(Counter(results.values()))}")
    digest = sha256(payload).hexdigest()
    print(f"Node and outcome SHA-256: {digest}")
    return digest


def main(argv=None):
    args = parse_args(argv)
    proof = checkout_proof(args.head, args.base, args.checkout, args.attempt)
    source = CriticalRun(args.run, args.head, proof)
    if args.audit_only:
        _, _, summary = source.read_artifact(args.directory, None, audit_only=True)
        environment(summary)
        print(f"Critical collection verified at {proof.checkout}. Execution pending.")
    else:
        results = source.verify(args.directory, args.partitions)
        print(f"Critical merge {proof.checkout} from base {proof.base} and head {args.head}, lock {proof.lock}")
        digest = report(args.directory, results)
        if args.github_output is not None:
            # Emit only after verified execution and successful results publication.
            with args.github_output.open("a", encoding="utf-8") as output:
                output.write(f"matrix_receipt={source.run}:{proof.attempt}:{proof.checkout}:"
                             f"{source.head}:{proof.base}:{digest}\n")


if __name__ == "__main__":
    main()
