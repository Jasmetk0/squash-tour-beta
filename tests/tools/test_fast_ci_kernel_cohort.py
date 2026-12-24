"""Negative controls for the isolated kernel-cohort prototype."""
import copy
import xml.etree.ElementTree as ET

import pytest

from tools.fast_ci_kernel_cohort import (
    REVIEWED_PLATFORMS, WITNESS_CASES, expected_cases, make_receipt,
    require_reviewed_pair, verify_receipt,
)
from tools.verify_critical_matrix import PLAN_SCHEMA


def report():
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", tests=str(len(WITNESS_CASES)),
                          errors="0", failures="0", skipped="0")
    for classname, name in sorted(expected_cases()):
        ET.SubElement(suite, "testcase", classname=classname, name=name)
    return root


def pair():
    left, right = sorted(REVIEWED_PLATFORMS)
    a = {
        "schema_version": PLAN_SCHEMA, "os": "Linux", "arch": "x86_64",
        "python": "3.11.18", "pytest": "9.2.0", "runner_image": "20261214.36.1",
        "identity": {"checkout_sha": "a" * 40, "pr_base_sha": "b" * 40,
                     "lock_sha256": "c" * 64, "installed_sha256": "d" * 64,
                     "settings_sha256": "e" * 64, "sqlite": "3.41.0",
                     "implementation": "CPython", "optimization": 0,
                     "host": {"platform": left, "python_native": "1" * 64, "native_tools": "2" * 64}},
    }
    b = copy.deepcopy(a)
    b["identity"]["host"]["platform"] = right
    return a, b


COLLECTION = {
    "name": "pytest-collection-attempt-1", "events_sha256": "3" * 64,
    "partition_counts": [1, 1, 1, 1], "partition_node_sha256": ["4" * 64] * 4,
}


def witness(a, b, raw):
    return make_receipt(a, b, run="50359349858", attempt="1", partition=3,
                        collection=COLLECTION, junit=raw)


def test_reviewed_pair_requires_exact_witness_and_rechecks_full_receipt():
    a, b = pair()
    raw = ET.tostring(report())
    receipt = witness(a, b, raw)
    assert verify_receipt(a, b, run="50359349858", attempt="1",
                          partition=3, collection=COLLECTION, junit=raw, receipt=receipt) == receipt


@pytest.mark.parametrize("damage", ["unknown", "same", "native_tools", "python_native", "lock_sha256",
                                     "checkout_sha", "settings_sha256", "installed_sha256", "python",
                                     "sqlite", "pytest", "optimization"])
def test_any_unreviewed_host_or_non_platform_change_fails(damage):
    a, b = pair()
    if damage == "unknown":
        b["identity"]["host"]["platform"] = "0" * 64
    elif damage == "same":
        b["identity"]["host"]["platform"] = a["identity"]["host"]["platform"]
    elif damage in ("native_tools", "python_native"):
        b["identity"]["host"][damage] = "0" * 64
    elif damage in ("python", "pytest"):
        b[damage] = "3.11.19" if damage == "python" else "9.2.1"
    elif damage == "sqlite":
        b["identity"][damage] = "3.41.1"
    elif damage == "optimization":
        b["identity"][damage] = 1
    else:
        b["identity"][damage] = "0" * len(b["identity"][damage])
    with pytest.raises(ValueError):
        require_reviewed_pair(a, b)


@pytest.mark.parametrize("damage", ["missing", "extra", "duplicated", "skipped", "failed", "error", "wrong"])
def test_witness_cannot_skip_replace_duplicate_or_omit_a_case(damage):
    a, b = pair()
    root = report()
    suite = root[0]
    if damage == "missing":
        suite.remove(suite[0])
    elif damage == "extra":
        ET.SubElement(suite, "testcase", classname="wrong", name="test_wrong")
    elif damage == "duplicated":
        suite[0].attrib = dict(suite[1].attrib)
    elif damage == "wrong":
        suite[0].set("name", "test_wrong")
    else:
        ET.SubElement(suite[0], {"skipped": "skipped", "failed": "failure", "error": "error"}[damage])
    with pytest.raises(ValueError):
        witness(a, b, ET.tostring(root))


@pytest.mark.parametrize("key, value", [("run", "1"), ("attempt", "2"), ("partition", 4),
                                        ("checkout", "0" * 40), ("junit_sha256", "0" * 64),
                                        ("current_identity", "0" * 64), ("reference_identity", "0" * 64),
                                        ("cases", []), ("collection", "pytest-collection-attempt-2"),
                                        ("collection_sha256", "0" * 64)])
def test_receipt_must_be_bound_to_same_run_attempt_partition_and_report(key, value):
    a, b = pair()
    raw = ET.tostring(report())
    receipt = witness(a, b, raw)
    receipt[key] = value
    with pytest.raises(ValueError, match="receipt"):
        verify_receipt(a, b, run="50359349858", attempt="1",
                       partition=3, collection=COLLECTION, junit=raw, receipt=receipt)


@pytest.mark.parametrize("damage", ["future", "zero", "wrong_hash", "bad_count", "bad_digest", "wrong_type"])
def test_witness_requires_the_verified_collection_artifact_and_plan(damage):
    a, b = pair()
    collection = copy.deepcopy(COLLECTION)
    if damage == "future":
        collection["name"] = "pytest-collection-attempt-2"
    elif damage == "zero":
        collection["partition_counts"][3] = 0
    elif damage == "wrong_hash":
        collection["events_sha256"] = "_"
    elif damage == "bad_count":
        collection["partition_counts"][3] = True
    elif damage == "bad_digest":
        collection["partition_node_sha256"].pop()
    else:
        collection = None
    with pytest.raises(ValueError):
        make_receipt(a, b, run="50359349858", attempt="1", partition=3,
                     collection=collection, junit=ET.tostring(report()))


@pytest.mark.parametrize("change", ["none", "wrong_job", "before", "after", "subprocess"])
def test_runner_remeasures_both_ends_and_does_not_certify_failed_witness(monkeypatch, change):
    from pathlib import Path
    from subprocess import CalledProcessError
    from tools import fast_ci_kernel_cohort as cohort

    a, b = pair()
    for key, value in {
        "GITHUB_RUN_ID": "50359349858", "GITHUB_RUN_ATTEMPT": "1",
        "GITHUB_JOB": "backend-critical-shards", "CRITICAL_PARTITION": "3",
        "GITHUB_EVENT_NAME": "pull_request",
    }.items():
        monkeypatch.setenv(key, value)
    if change == "wrong_job":
        monkeypatch.setenv("GITHUB_JOB", "backend-preflight")
    states = iter([a if change == "before" else b, a if change == "after" else b])
    monkeypatch.setattr(cohort, "live_environment", lambda: next(states))
    calls = []

    def run(args, *, env, check, timeout):
        calls.append(args)
        assert args[-len(WITNESS_CASES):] == list(WITNESS_CASES)
        assert env["GITHUB_EVENT_NAME"] == "fast_ci_kernel_qualification"
        assert check is True and timeout == 180
        if change == "subprocess":
            raise CalledProcessError(1, args)
        Path(args[args.index("--junitxml") + 1]).write_bytes(ET.tostring(report()))
    monkeypatch.setattr(cohort.subprocess, "run", run)
    kwargs = {"run": "50359349858", "attempt": "1", "partition": 3, "collection": COLLECTION}
    if change == "none":
        receipt, raw = cohort.run_witness(a, b, **kwargs)
        assert verify_receipt(a, b, **kwargs, junit=raw, receipt=receipt) == receipt
    else:
        with pytest.raises((ValueError, CalledProcessError)):
            cohort.run_witness(a, b, **kwargs)
    assert len(calls) == int(change not in ("wrong_job", "before"))
