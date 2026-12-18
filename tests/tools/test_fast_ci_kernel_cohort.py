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


def witness(a, b, raw):
    return make_receipt(a, b, run="50359349858", attempt="1", partition=3, junit=raw)


def test_reviewed_pair_requires_exact_witness_and_rechecks_full_receipt():
    a, b = pair()
    raw = ET.tostring(report())
    receipt = witness(a, b, raw)
    assert verify_receipt(a, b, run="50359349858", attempt="1",
                          partition=3, junit=raw, receipt=receipt) == receipt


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
                                        ("cases", [])])
def test_receipt_must_be_bound_to_same_run_attempt_partition_and_report(key, value):
    a, b = pair()
    raw = ET.tostring(report())
    receipt = witness(a, b, raw)
    receipt[key] = value
    with pytest.raises(ValueError, match="receipt"):
        verify_receipt(a, b, run="50359349858", attempt="1",
                       partition=3, junit=raw, receipt=receipt)
