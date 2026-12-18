"""Prototype: explicitly reviewed kernel cohorts for Fast CI.

No caller in the live verifier yet.  A different kernel is never accepted
without a local exact-case witness; the existing schema-4 gate stays strict.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .verify_critical_matrix import (
    PLAN_SCHEMA, action_id, environment, valid_digest, valid_sha,
)

# Run 50359349858: identical five non-kernel component digests, different
# kernel digests. Pin both aggregate digests, not a general kernel exception.
REVIEWED_PLATFORMS = frozenset({
    "f11ff54d2bad352ccbe91e975629adfbf2aaa39f3a26195dfc77b567fee8da6c",
    "615d8f06a023f542c1ed96a8c5b7fa1cd4ee8a6456ea7fdc017372083fd03ccf",
})

# Exact, unparametrized controls for real Gen II storage ownership, corruption
# refusal, native OpenSSL checkpoint state and deterministic match/RNG bytes.
WITNESS_CASES = (
    "tests/experiment_gen2/test_native_empty_ledger.py::test_numeric_confirmation_or_stale_second_writer_cannot_append",
    "tests/experiment_gen2/test_native_empty_ledger.py::test_saved_hash_checked_before_exposing_authored_roster",
    "tests/experiment_gen2/test_gen2_native_encoding.py::test_checkpoint_continuation_verifies_abi_and_buffer_boundaries",
    "tests/domain/test_match_engine_performance_equivalence.py::test_real_match_is_byte_identical_to_the_pre_change_engine",
    "tests/domain/test_match_engine_performance_equivalence.py::test_lazy_generator_draws_the_identical_sequence",
)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require_reviewed_pair(reference, current):
    """Only the observed pair, with all other measured inputs exactly equal."""
    for summary in (reference, current):
        if (summary.get("schema_version") != PLAN_SCHEMA
                or summary.get("os") != "Linux" or summary.get("arch") != "x86_64"):
            raise ValueError("Invalid live kernel qualification environment")
        environment(summary)
        identity = summary["identity"]
        if not all(valid_sha(identity.get(k)) for k in ("checkout_sha", "pr_base_sha")):
            raise ValueError("Invalid kernel qualification checkout")
        if not valid_digest(identity.get("lock_sha256")):
            raise ValueError("Invalid kernel qualification lock")
        if identity.get("implementation") != "CPython" or type(identity.get("optimization")) is not int or identity["optimization"] != 0:
            raise ValueError("Invalid kernel qualification implementation")

    left, right = reference["identity"], current["identity"]
    pair = {left["host"]["platform"], right["host"]["platform"]}
    if pair != REVIEWED_PLATFORMS:
        raise ValueError("Unknown or identical kernel platform pair")
    # environment() checks shape and all digests, plus Python/pytest/SQLite.
    # It returns (... common fields ..., platform, python_native, native_tools).
    a, b = environment(reference), environment(current)
    if a[:-3] != b[:-3] or a[-2:] != b[-2:]:
        raise ValueError("Non-platform qualification drift")
    def without_platform(identity):
        return {**identity, "host": {k: v for k, v in identity["host"].items() if k != "platform"}}
    if without_platform(left) != without_platform(right):
        raise ValueError("Non-platform execution identity drift")


def expected_cases():
    return frozenset(
        (path[:-3].replace("/", "."), name)
        for path, name in (case.split("::") for case in WITNESS_CASES)
    )


def check_junit(raw):
    """Refuse extra, skipped, failed or duplicate cases; bind actual report bytes."""
    if len(raw) > 1024 * 1024:
        raise ValueError("Oversized qualification witness")
    root = ET.fromstring(raw)
    if root.tag != "testsuites" or any(child.tag != "testsuite" for child in root):
        raise ValueError("Invalid qualification witness root")
    suites = list(root)
    if len(suites) != 1:
        raise ValueError("Invalid qualification witness suites")
    suite = suites[0]
    if (suite.get("tests") != str(len(WITNESS_CASES))
            or any(suite.get(key) != "0" for key in ("errors", "failures", "skipped"))):
        raise ValueError("Incomplete or unsuccessful qualification witness")
    rows = suite.findall("testcase")
    seen = [(row.get("classname"), row.get("name")) for row in rows]
    if (len(seen) != len(WITNESS_CASES) or set(seen) != expected_cases()
            or any(list(row) for row in rows)):
        raise ValueError("Unexpected qualification witness case")
    return hashlib.sha256(raw).hexdigest()


def make_receipt(reference, current, *, run, attempt, partition, junit):
    require_reviewed_pair(reference, current)
    action_id(run)
    action_id(attempt)
    if type(partition) is not int or partition < 0:
        raise ValueError("Invalid qualification partition")
    return {
        "version": 1, "run": run, "attempt": attempt, "partition": partition,
        "checkout": current["identity"]["checkout_sha"],
        "reference_identity": digest(reference),
        "current_identity": digest(current),
        "junit_sha256": check_junit(junit),
        "cases": list(WITNESS_CASES),
    }


def verify_receipt(reference, current, *, run, attempt, partition, junit, receipt):
    """An aggregate must reconstruct this from report bytes and exact identities."""
    expected = make_receipt(reference, current, run=run, attempt=attempt,
                            partition=partition, junit=junit)
    if type(receipt) is not dict or digest(receipt) != digest(expected):
        raise ValueError("Qualification receipt mismatch")
    return expected


def live_environment():
    # Keep production identity checks and tracked-source checks in one place.
    import pytest
    from .pytest_telemetry import fast_ci_identity

    return {
        "schema_version": PLAN_SCHEMA, "identity": fast_ci_identity(),
        "python": platform.python_version(), "pytest": pytest.__version__,
        "runner_image": os.environ.get("ImageVersion"), "os": platform.system(),
        "arch": platform.machine(),
    }


def run_witness(reference, current, *, run, attempt, partition):
    """Run on this exact runner, not just another runner with the same label.

    The caller must pass the normalized environment fields used by live_environment.
    A later live integration must attach both return values to the shard's verified
    same-run artifact and independently recheck them in the final aggregate.
    """
    require_reviewed_pair(reference, current)
    if (os.environ.get("GITHUB_RUN_ID") != run
            or os.environ.get("GITHUB_RUN_ATTEMPT") != attempt
            or os.environ.get("GITHUB_JOB") != "backend-critical-shards"
            or os.environ.get("CRITICAL_PARTITION") != str(partition)
            or os.environ.get("GITHUB_EVENT_NAME") != "pull_request"):
        raise ValueError("Qualification runner identity mismatch")
    if live_environment() != current:
        raise ValueError("Qualification environment changed before witness")
    with tempfile.TemporaryDirectory(prefix="fast-ci-kernel-witness-") as directory:
        report = Path(directory) / "witness.xml"
        # This is explicit test-file acceptance, not the changed-file selector.
        env = {**os.environ, "GITHUB_EVENT_NAME": "fast_ci_kernel_qualification"}
        subprocess.run(
            [sys.executable, "-m", "pytest", "-o", "addopts=", "-o", "junit_family=xunit2",
             "-q", "--maxfail=1", "--junitxml", str(report), *WITNESS_CASES],
            env=env, check=True, timeout=180,
        )
        junit = report.read_bytes()
    if live_environment() != current:
        raise ValueError("Qualification environment changed during witness")
    receipt = make_receipt(reference, current, run=run, attempt=attempt,
                           partition=partition, junit=junit)
    return receipt, junit
