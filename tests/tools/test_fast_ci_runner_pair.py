import json
from copy import deepcopy
from pathlib import Path
from xml.etree import ElementTree

import pytest

from tools.probe_fast_ci_host import FIXED, HASHES
from tools.probe_fast_ci_pair import CASES, IMAGE, MODES, SCHEMA, compare, main, observed_passes

OLD, NEW = "20261129.15.1", "20261214.36.1"
CHECKOUT = "a" * 40


def sample(label, image, mode="native"):
    pinned = mode == "pinned"
    return {
        "schema": SCHEMA, "diagnostic_only": True, "run": "12", "attempt": "1",
        "sample": label, "mode": mode, "oci_image": IMAGE if pinned else None, "passed": list(CASES),
        "snapshot": {
            **FIXED, **dict.fromkeys(HASHES, "b" * 64), "image": image,
            "checkout": CHECKOUT, "libc": "glibc 2.43", "soabi": "cpython-311-x86_64-linux-gnu",
            "python": "3.11.18", "pytest": "9.2.0", "sqlite": "3.46.1",
            **({"distro": "debian", "release": "12"} if pinned else {}),
        },
    }


def decision(*reports, modes=("native",)):
    return compare(reports, run="12", attempt="1", checkout=CHECKOUT, modes=modes)["results"]


def test_same_image_is_an_inconclusive_control():
    assert decision(sample("a", OLD), sample("b", OLD))["native"]["status"] == "same_image_only"


def test_old_and_new_are_compared_in_same_run_without_approval():
    cases = sample("a", OLD), sample("b", NEW), sample("a", OLD, "pinned"), sample("b", NEW, "pinned")
    assert all(row["status"] == "bounded_cross_image_agreement" for row in decision(*cases, modes=MODES).values())
    changed = deepcopy(cases)
    changed[1]["snapshot"]["sqlite_build"] = "c" * 64
    result = decision(*changed, modes=MODES)
    assert result["native"]["status"] == "runtime_drift"
    assert result["native"]["runtime_differences"] == ["sqlite_build"]
    assert result["pinned"]["status"] == "bounded_cross_image_agreement"


@pytest.mark.parametrize("damage", ["duplicate", "absent", "run", "attempt", "checkout", "stale_image",
                                    "oci", "passing_node", "distro", "extra", "type"])
def test_contradictory_evidence_fails_closed(damage):
    reports = [sample("a", OLD), sample("b", NEW), sample("a", OLD, "pinned"), sample("b", NEW, "pinned")]
    if damage == "duplicate":
        reports[1]["sample"] = "a"
    elif damage == "absent":
        reports.pop()
    elif damage in {"run", "attempt"}:
        reports[1][damage] = "2"
    elif damage in {"checkout", "distro"}:
        reports[1]["snapshot"][damage] = "b" * 40
    elif damage == "stale_image":
        reports[3]["snapshot"]["image"] = OLD
    elif damage == "oci":
        reports[3]["oci_image"] = "python:3.11.18"
    elif damage == "extra":
        reports[3]["path"] = "/secret"
    elif damage == "type":
        reports[3]["snapshot"] = []
    else:
        reports[1]["passed"] = list(CASES[:1])
    with pytest.raises((ValueError, TypeError)):
        decision(*reports, modes=MODES)


@pytest.mark.parametrize(("damage", "passes"), [(None, True), ("missing", False), ("duplicate", False),
                                              ("failure", False), ("error", False), ("skipped", False)])
def test_proof_requires_real_passing_case_set(tmp_path, damage, passes):
    root = ElementTree.Element("testsuites")
    suite = ElementTree.SubElement(root, "testsuite")
    for node in CASES[:1] if damage == "missing" else CASES:
        path, name = node.split("::")
        row = ElementTree.SubElement(suite, "testcase", classname=path[:-3].replace("/", "."), name=name)
    if damage == "duplicate":
        suite.append(row)
    if damage in {"failure", "error", "skipped"}:
        ElementTree.SubElement(row, damage)
    target = tmp_path / "cases.xml"
    ElementTree.ElementTree(root).write(target)
    if passes:
        assert observed_passes(target) == list(CASES)
    else:
        with pytest.raises(ValueError):
            observed_passes(target)


def test_cli_holds_same_image_at_nonzero(tmp_path, capsys, monkeypatch):
    paths = [tmp_path / f"{label}.json" for label in "ab"]
    for path in paths:
        path.write_text(json.dumps(sample(path.stem, OLD)))
    monkeypatch.setattr("sys.argv", ["probe", "compare", "12", "1", CHECKOUT, *map(str, paths)])
    assert main() == 1
    assert json.loads(capsys.readouterr().out)["diagnostic_only"] is True
    paths[1].write_text(json.dumps(sample("b", NEW)))
    assert main() == 0
    assert json.loads(capsys.readouterr().out)["results"]["native"]["status"] == "bounded_cross_image_agreement"
    paths[1].write_text('{"run": "12","run": "12"}')
    assert main() == 2
    assert json.loads(capsys.readouterr().out) == {"diagnostic_only": True, "not_comparable": True}


def test_workflow_requires_manual_owned_exact_target_no_acceptance_upload():
    import yaml

    workflow = Path(".github/workflows/test-suite-runner-probe.yml").read_text()
    spec = yaml.load(workflow, Loader=yaml.BaseLoader)
    assert set(spec["on"]) == {"workflow_dispatch"}
    assert spec["on"]["workflow_dispatch"]["inputs"]["checkout"]["required"] == "true"
    assert spec["permissions"] == {"contents": "read"}
    job, = spec["jobs"].values()
    assert job["strategy"]["matrix"] == {"sample": ["a", "b"]}
    assert job["runs-on"] == "ubuntu-26.04" and int(job["timeout-minutes"]) <= 8
    assert '"$APPROVED_CHECKOUT" == "$GITHUB_SHA"' in job["steps"][0]["run"]
    assert "pytest-shard" not in workflow and "critical-results" not in workflow
    assert "persist-credentials: false" in workflow
